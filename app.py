from flask import Flask, render_template, request, redirect
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from PyPDF2 import PdfReader
from docx import Document
import os

app = Flask(__name__)

# ---------------- CONFIG ---------------- #
app.config['SECRET_KEY'] = 'secret123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"

# ---------------- DATABASE ---------------- #
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------- ROUTES ---------------- #

@app.route('/')
def home():
    return redirect('/login')

# 🔐 REGISTER
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            return "⚠️ Username and password required"

        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return "⚠️ Username already exists"

        hashed_password = generate_password_hash(password)

        user = User(username=username, password=hashed_password)
        db.session.add(user)
        db.session.commit()

        return redirect('/login')

    return render_template('register.html')

# 🔐 LOGIN
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            return "⚠️ Enter both username and password"

        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect('/analyzer')

        return "❌ Invalid credentials"

    return render_template('login.html')

# 🔓 LOGOUT
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect('/login')

# 📄 ANALYZER PAGE
@app.route('/analyzer')
@login_required
def analyzer():
    return render_template('index.html')

# 🧠 ANALYZE (UPDATED WITHOUT JOB DESCRIPTION)
@app.route('/analyze', methods=['POST'])
@login_required
def analyze():
    text = ""

    # -------- RESUME TEXT -------- #
    if request.form.get('resume_text') and request.form['resume_text'].strip():
        text = request.form['resume_text']

    # -------- FILE UPLOAD -------- #
    elif 'resume_file' in request.files:
        file = request.files['resume_file']

    if file.filename == '':
        return "❌ No file selected"

    filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
    file.save(filepath)

    # 📄 PDF
    if file.filename.endswith('.pdf'):
        reader = PdfReader(filepath)
        for page in reader.pages:
            content = page.extract_text()
            if content:
                text += content + " "

    # 📄 DOCX
    elif file.filename.endswith('.docx'):
        doc = Document(filepath)
        for para in doc.paragraphs:
            text += para.text + " "

    # 📄 DOC (older format - limited support)
    elif file.filename.endswith('.doc'):
        return "⚠️ .doc format not fully supported. Please upload .docx or PDF"

    else:
        return "❌ Unsupported file format"

    # -------- CLEAN TEXT -------- #
    text = text.lower().strip()

    # -------- SKILLS DATABASE -------- #
    skills = [
        'python', 'java', 'html', 'css', 'javascript',
        'react', 'node', 'machine learning', 'sql',
        'mongodb', 'flask', 'django', 'aws', 'tensorflow'
    ]

    # -------- FIND SKILLS IN RESUME -------- #
    found = []
    for skill in skills:
        if skill in text:
            found.append(skill)

    # -------- MATCHED & MISSING -------- #
    matched = found
    missing = list(set(skills) - set(found))

    # -------- SCORE -------- #
    score = int((len(found) / len(skills)) * 100)

    # -------- SUGGESTIONS -------- #
    suggestions = []

    if len(found) < 3:
        suggestions.append("Add more relevant technical skills")

    if "project" not in text:
        suggestions.append("Add project experience")

    if "intern" not in text:
        suggestions.append("Add internship experience")

    if score > 80:
        suggestions.append("Strong resume 👍")

    # -------- DEBUG -------- #
    print("TEXT:", text[:200])
    print("FOUND:", found)
    print("MISSING:", missing)
    print("SCORE:", score)

    return render_template(
        "result.html",
        score=score,
        matched=matched,
        missing=missing,
        suggestions=suggestions
    )

# ---------------- RUN ---------------- #
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)