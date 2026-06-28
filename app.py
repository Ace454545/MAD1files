from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from models import db, User
from datetime import timedelta
from functools import wraps
from admin_routes import admin_bp
from user_routes import user_bp

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///park.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'supersecret'
app.permanent_session_lifetime = timedelta(minutes=30)
app.register_blueprint(admin_bp)
app.register_blueprint(user_bp)

db.init_app(app)
with app.app_context():
    db.create_all()
    if not User.query.filter_by(email='admin@spark.com').first():
        db.session.add(User(email='admin@spark.com', password='admin', name='admin'))
        db.session.commit() 

def if_user_logged_in():
    return 'user' in session

@app.route('/register', methods=['GET', 'POST'])
def register():
    if if_user_logged_in():
        return render_template(
            '/pop/alert_redirect.html',
            message='You are already logged in.',
            redirect_url='/user/home',
            delay=2
        )

    if request.method == 'POST':
        name = request.form['name']
        password = request.form['password']
        email = request.form['email']
        con=request.form['con']

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return render_template(
                '/pop/alert_redirect.html',
                message='User already exists. Please login instead.',
                redirect_url='/login',
                delay=2
            )
        if con!=password:
            return render_template('/pop/alert_redirect.html',
                                   message='Confirmation password is not matching',
                                   redirect_url='/register',
                                   delay=3)

        new_user = User(name=name, password=password, email=email)
        db.session.add(new_user)
        db.session.commit()

        return render_template(
            '/pop/alert_redirect.html',
            message='Registration successful! Please login.',
            redirect_url='/login',
            delay=2
        )

    return render_template("info/register.html", active_page="register")



@app.route('/login', methods=['GET', 'POST'])
def login():
    if if_user_logged_in():
        return render_template(
            '/pop/alert_redirect.html',
            message='You are already logged in.',
            redirect_url='/user/home',
            delay=2
        )

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = User.query.filter_by(email=email).first()

        if not user or user.password != password:
            return render_template(
                '/pop/alert_redirect.html',
                message='Invalid credentials. Please try again.',
                redirect_url='/login',
                delay=2
            )

        # Successful login
        session['user'] = user.email
        session.permanent = True
        if session['user'] == 'admin@spark.com':
            return render_template(
                '/pop/alert_redirect.html',
                message='Welcome admin! Redirecting to admin dashboard...',
                redirect_url='/admin/home',
                delay=2
            )
        else:
            return render_template(
                '/pop/alert_redirect.html',
                message='Login successful. Redirecting...',
                redirect_url='/user/home',
                delay=2
            )

    return render_template("info/login.html", active_page="login")

        

@app.route('/logout', methods=['GET','POST'])
def logout():
    if not if_user_logged_in():
        return jsonify({'msg': 'No user logged in'}), 400
    else:
        session.clear()
        return render_template("info/login.html", active_page="login")

@app.route('/', methods=['GET'])
def index():
    return render_template('/info/about.html')
    


if __name__ == '__main__':
    app.run(debug=True, port=5050)