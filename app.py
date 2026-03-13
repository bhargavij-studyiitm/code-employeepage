import requests
import csv
import os
from flask import Flask, render_template, redirect, url_for, session, flash, request
from datetime import datetime, timedelta
from functools import wraps
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# -------------------------------------------------
# FLASK APP CONFIGURATION
# -------------------------------------------------

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')

# ⚡ DYNAMIC CONFIGURATION - Works for both local and production
IS_PRODUCTION = os.getenv('FLASK_ENV') == 'production'
app.config['SESSION_COOKIE_SECURE'] = IS_PRODUCTION  # HTTPS only in production
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = timedelta(days=30)

# Google OAuth Configuration
app.config['GOOGLE_CLIENT_ID'] = os.getenv('GOOGLE_CLIENT_ID')
app.config['GOOGLE_CLIENT_SECRET'] = os.getenv('GOOGLE_CLIENT_SECRET')
app.config['GOOGLE_DISCOVERY_URL'] = 'https://accounts.google.com/.well-known/openid-configuration'

# Access Control Configuration
ALLOWED_DOMAINS = os.getenv('ALLOWED_DOMAINS', 'iitm.ac.in').split(',')
ALLOWED_EMAILS = os.getenv('ALLOWED_EMAILS', '').split(',') if os.getenv('ALLOWED_EMAILS') else []

# -------------------------------------------------
# GOOGLE SHEET CONFIG
# -------------------------------------------------

GOOGLE_SHEET_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/e/"
    "2PACX-1vRWxYCp46X3bjAXYFrB0P7By8P8A4kDUkCSpkb09LnSr-NpeVBhbAE3ETgHvkpfszG_U8U9mApXZwmc"
    "/pub?gid=1235795060&single=true&output=csv"
)

# -------------------------------------------------
# TEAM NAME NORMALIZATION
# -------------------------------------------------

TEAM_NAME_MAP = {
    "POD Ops": "BS Degree - Support",
    "Portal": "BS Degree - Portal",
    "Tech & Data": "BS Degree - Tech and Data",
    "Course Instructor": "BS Degree - Instructors",
    "IIC": "BS Degree - IIC",
    "Student affairs": "BS Degree - Student Affairs",
    "CODE Chapter": "BS Degree - CODE Chapters",
    "NPTEL Support": "NPTEL - Support",
    "NPTEL Portal": "NPTEL - Portal",
    "Local chapter": "NPTEL - Local Chapter",
    "NPTEL Tech": "NPTEL - Tech",
    "Support": "WMT - Support and Portal",
    "Portal (WMT)": "WMT - Course Management",
    "Industry relationships & Outreach": "WMT - Industry Relationship",
    "School Connect Team": "School Connect",
    "Executive Education": "Executive Education",
    "Code ex/workshops": "Workshops",
    "ICMAI": "ICMAI",
    "Accounts - CODE/NPTEL": "Accounts",
    "BS Degree Accounts": "Accounts",
    "CODE - Accounts": "Accounts",
    "CODE Marketing": "Marketing",
    "Marketing": "Marketing",
    "Text / Translation": "Translation and Transcription",
    "Text Transcription": "Translation and Transcription",
    "Translation": "Translation and Transcription",
    "LC + Exam": "Exam",
    "Exams + Soft skill": "Exam",
    "Studio Team": "Studio",
    "CSR": "CSR",
    "Dev": "Tech team",
    "Developer": "Tech team",
    "CODE - Development": "Tech team",
    "SEEK": "SEEK",
    "Workflow": "Workflow"
}

# -------------------------------------------------
# ROLE RANKING
# -------------------------------------------------

ROLE_RANK = {
    "Vice President": 1,
    "Head": 1,
    "Program Manager": 1,
    "Senior Manager": 2,
    "Technical Lead": 2,
    "Project Manager": 1,
    "Assistant Manager": 2.7,
    "Lead": 2.9,
    "Senior Teaching Fellow": 1,
    "Senior Instructor": 2,
    "Senior Visual Editor": 3,
    "Senior Software Developer": 3,
    "Senior Data Analyst": 3,
    "Senior Executive": 3,
    "Consultant": 4,
    "Manager": 2.5,
    "Instructor": 3,
    "Visual Editor": 4,
    "Software Developer": 4,
    "Software Tester": 4,
    "Project Officer": 4,
    "Part Time Course Instructor": 5,
    "Junior Executive": 6,
    "Trainee": 7
}

def get_role_rank(role):
    role = role.strip()
    if role in ROLE_RANK:
        return ROLE_RANK[role]
    for key in ROLE_RANK:
        if key.lower() in role.lower():
            return ROLE_RANK[key]
    return 999

# -------------------------------------------------
# OAUTH HELPER FUNCTIONS
# -------------------------------------------------

def get_google_provider_cfg():
    """Get Google's OAuth configuration"""
    return requests.get(app.config['GOOGLE_DISCOVERY_URL']).json()

def is_email_allowed(email):
    """Check if email is from allowed domain or in allowed list"""
    if not email:
        return False
    
    email = email.lower().strip()
    
    # Check if email is in explicit allowed list
    if email in [e.lower().strip() for e in ALLOWED_EMAILS if e]:
        return True
    
    # Check if email domain is allowed
    email_domain = email.split('@')[-1] if '@' in email else ''
    return any(email_domain == domain.strip() for domain in ALLOWED_DOMAINS if domain.strip())

# -------------------------------------------------
# AUTHENTICATION DECORATOR
# -------------------------------------------------

def login_required(f):
    """Decorator to require login for routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_email' not in session:
            flash('Please log in to access the employee directory.', 'warning')
            return redirect(url_for('login'))
        
        # Double-check email is still allowed
        if not is_email_allowed(session.get('user_email')):
            session.clear()
            flash('Your email domain is not authorized to access this page.', 'error')
            return redirect(url_for('login'))
        
        return f(*args, **kwargs)
    return decorated_function

# -------------------------------------------------
# GOOGLE SHEET FETCH
# -------------------------------------------------

def get_employee_data():
    employee_list = []

    try:
        response = requests.get(GOOGLE_SHEET_CSV_URL, timeout=10)
        response.raise_for_status()
        response.encoding = "utf-8"

        reader = csv.DictReader(response.text.splitlines())

        for row in reader:
            # Clean text
            for key, value in row.items():
                if isinstance(value, str):
                    row[key] = value.strip()

            # Badge
            years = int(row.get("yearsAtCODE", 0) or 0)
            row["badgeURL"] = (
                f"/static/images/badges/badge{years}.jpg" if years >= 0 else None
            )

            # Photo
            photo = row.get("photoURL", "")
            file_id = None

            if "/d/" in photo:
                file_id = photo.split("/d/")[1].split("/")[0]
            elif "?id=" in photo:
                file_id = photo.split("?id=")[1]

            row["directPhotoURL"] = (
                f"https://lh3.googleusercontent.com/d/{file_id}"
                if file_id
                else "/static/images/default-avatar.png"
            )

            original_team = row.get("teamname", "").strip()
            row["normalized_teamname"] = TEAM_NAME_MAP.get(original_team, original_team)

            employee_list.append(row)

    except Exception as e:
        print("❌ Google Sheet fetch error:", e)

    return employee_list

# -------------------------------------------------
# AUTHENTICATION ROUTES
# -------------------------------------------------

@app.route('/employee/login')
def login():
    """Login page with Google OAuth button"""
    # If already logged in, redirect to home
    if 'user_email' in session and is_email_allowed(session['user_email']):
        return redirect(url_for('home'))
    
    return render_template('login.html', allowed_domains=ALLOWED_DOMAINS)

@app.route('/employee/google-login')
def google_login():
    """Redirect to Google OAuth - DYNAMIC for local/production"""
    google_provider_cfg = get_google_provider_cfg()
    authorization_endpoint = google_provider_cfg["authorization_endpoint"]

    # ⚡ DYNAMIC REDIRECT URI - uses Flask's url_for with _external=True
    # Automatically becomes:
    #   - http://localhost:5000/employee/google-callback (local)
    #   - https://code.iitm.ac.in/employee/google-callback (production)
    redirect_uri = url_for('google_callback', _external=True)
    
    print(f"🔗 OAuth redirect URI: {redirect_uri}")  # Debug log
    
    # Build authorization URL
    auth_url = (
        f"{authorization_endpoint}?"
        f"client_id={app.config['GOOGLE_CLIENT_ID']}&"
        f"redirect_uri={redirect_uri}&"
        f"response_type=code&"
        f"scope=openid email profile&"
        f"access_type=offline"
    )
    
    return redirect(auth_url)

@app.route('/employee/google-callback')
def google_callback():
    """Handle Google OAuth callback - DYNAMIC for local/production"""
    code = request.args.get('code')
    
    if not code:
        flash('Authentication failed. Please try again.', 'error')
        return redirect(url_for('login'))
    
    try:
        # Get tokens
        google_provider_cfg = get_google_provider_cfg()
        token_endpoint = google_provider_cfg["token_endpoint"]
        
        # ⚡ DYNAMIC REDIRECT URI - must match the one used in google_login()
        redirect_uri = url_for('google_callback', _external=True)
        
        print(f"🔗 Token exchange redirect URI: {redirect_uri}")  # Debug log
        
        token_data = {
            'code': code,
            'client_id': app.config['GOOGLE_CLIENT_ID'],
            'client_secret': app.config['GOOGLE_CLIENT_SECRET'],
            'redirect_uri': redirect_uri,  # ✅ DYNAMIC!
            'grant_type': 'authorization_code'
        }
        
        token_response = requests.post(token_endpoint, data=token_data)
        tokens = token_response.json()
        
        # Check for errors
        if 'error' in tokens:
            print(f"❌ Token error: {tokens}")
            flash(f"Authentication error: {tokens.get('error_description', 'Unknown error')}", 'error')
            return redirect(url_for('login'))
        
        # Get user info
        userinfo_endpoint = google_provider_cfg["userinfo_endpoint"]
        headers = {'Authorization': f'Bearer {tokens["access_token"]}'}
        user_info = requests.get(userinfo_endpoint, headers=headers).json()
        
        email = user_info.get('email')
        
        print(f"✅ User authenticated: {email}")  # Debug log
        
        # Check if email is allowed
        if not is_email_allowed(email):
            print(f"❌ Access denied for: {email}")
            flash(f'Access denied. Only emails from {", ".join(ALLOWED_DOMAINS)} are allowed.', 'error')
            return redirect(url_for('login'))
        
        # Store user info in session
        session['user_email'] = email
        session['user_name'] = user_info.get('name', email.split('@')[0])
        session['user_picture'] = user_info.get('picture')
        
        print(f"✅ Session created for: {session['user_name']}")
        flash(f'Welcome, {session["user_name"]}!', 'success')
        return redirect(url_for('home'))
        
    except Exception as e:
        print(f"❌ OAuth error: {e}")
        import traceback
        traceback.print_exc()
        flash('Authentication error. Please try again.', 'error')
        return redirect(url_for('login'))

@app.route('/employee/logout')
def logout():
    """Logout user"""
    user_name = session.get('user_name', 'User')
    session.clear()
    flash(f'Goodbye, {user_name}! You have been logged out.', 'info')
    return redirect(url_for('login'))

# -------------------------------------------------
# PROTECTED ROUTES
# -------------------------------------------------

@app.route("/employee")
@app.route("/employee/")
@login_required
def home():
    """Main employee directory page - now protected by OAuth"""
    employees_unsorted = get_employee_data()

    employees = sorted(
        employees_unsorted,
        key=lambda e: (
            get_role_rank(e.get("designation", "")),
            -int(e.get("yearsAtCODE", 0) or 0),
            e.get("fullName", "").lower(),
        ),
    )

    # 🎉 Anniversary logic
    today = datetime.now()
    celebrants = []

    for emp in employees:
        doj = emp.get("joinDate")
        if doj:
            try:
                doj_date = datetime.strptime(doj, "%m/%d/%Y")
                if doj_date.day == today.day and doj_date.month == today.month:
                    emp["new_years_count"] = today.year - doj_date.year
                    celebrants.append(emp)
            except ValueError:
                pass

    # 📊 Org chart stats
    team_stats = {}
    for emp in employees:
        team = emp.get("normalized_teamname", "Unknown")
        role = emp.get("designation", "Unknown")
        team_stats.setdefault(team, {})
        team_stats[team][role] = team_stats[team].get(role, 0) + 1

    return render_template(
        "index.html",
        employees=employees,
        celebrants=celebrants,
        team_stats=team_stats,
        user_name=session.get('user_name'),
        user_email=session.get('user_email'),
        user_picture=session.get('user_picture')
    )

# -------------------------------------------------
# RUN APP
# -------------------------------------------------

if __name__ == "__main__":
    # Print configuration on startup
    print("\n" + "="*60)
    print("🚀 CODE Employee Directory - OAuth Protected")
    print("="*60)
    print(f"Environment: {'PRODUCTION ⚡' if IS_PRODUCTION else 'DEVELOPMENT 🔧'}")
    print(f"Client ID: {app.config['GOOGLE_CLIENT_ID'][:30]}...")
    print(f"Allowed domains: {', '.join(ALLOWED_DOMAINS)}")
    print(f"Secure cookies: {app.config['SESSION_COOKIE_SECURE']}")
    print("="*60)
    print("📍 Routes:")
    print("   Login:    /employee/login")
    print("   Home:     /employee")
    print("   Logout:   /employee/logout")
    print("="*60 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)