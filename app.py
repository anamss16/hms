import os
from flask import Flask, redirect, url_for, request, make_response, g
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect
from database import init_db, get_db, close_db
from translations import get_translation


def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'hms-secret-key-change-in-production')

    # CSRF Protection
    csrf = CSRFProtect(app)

    # Initialize database
    init_db()

    # Flask-Login setup
    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'

    class User:
        def __init__(self, id, username, email, role):
            self.id = id
            self.username = username
            self.email = email
            self.role = role
            self.is_authenticated = True
            self.is_active = True
            self.is_anonymous = False

        def get_id(self):
            return str(self.id)

    @login_manager.user_loader
    def load_user(user_id):
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        close_db(db)
        if user:
            return User(user['id'], user['username'], user['email'], user['role'])
        return None

    # Store User class on app for access in blueprints
    app.User = User

    # Language middleware
    @app.before_request
    def set_language():
        g.lang = request.cookies.get('hms_lang', 'en')
        if g.lang not in ('en', 'hi'):
            g.lang = 'en'

    @app.context_processor
    def inject_translation():
        def _(key):
            return get_translation(key, g.get('lang', 'en'))
        return dict(_=_, current_lang=g.get('lang', 'en'))

    @app.route('/set-language/<lang>')
    def set_language(lang):
        if lang not in ('en', 'hi'):
            lang = 'en'
        response = make_response(redirect(request.referrer or '/'))
        response.set_cookie('hms_lang', lang, max_age=365 * 24 * 60 * 60)
        return response

    # Register blueprints
    from auth import auth_bp
    from admin import admin_bp
    from doctor import doctor_bp
    from patient import patient_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(doctor_bp, url_prefix='/doctor')
    app.register_blueprint(patient_bp, url_prefix='/patient')

    # Exempt AJAX endpoints from CSRF for fetch calls
    csrf.exempt('patient.available_slots')

    @app.route('/')
    def index():
        if current_user.is_authenticated:
            if current_user.role == 'admin':
                return redirect(url_for('admin.dashboard'))
            elif current_user.role == 'doctor':
                return redirect(url_for('doctor.dashboard'))
            elif current_user.role == 'patient':
                return redirect(url_for('patient.dashboard'))
        return redirect(url_for('auth.login'))

    return app


app = create_app()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
