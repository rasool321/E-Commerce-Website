from flask import Flask, render_template, flash, redirect, url_for, session, request
from wtforms import Form, StringField, TextAreaField, PasswordField, validators, SelectField
from passlib.hash import sha256_crypt
from functools import wraps
from flask_uploads import UploadSet, configure_uploads, IMAGES
import timeit
import datetime
import os
from wtforms.fields import EmailField
import pymysql
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.urandom(24)
app.config['UPLOADED_PHOTOS_DEST'] = 'static/image/product'
photos = UploadSet('photos', IMAGES)
configure_uploads(app, photos)

# Database configuration
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = '123456'
app.config['MYSQL_DB'] = 'ecommerce'

def get_db_connection():
    """Create and return a database connection"""
    return pymysql.connect(
        host=app.config['MYSQL_HOST'],
        user=app.config['MYSQL_USER'],
        password=app.config['MYSQL_PASSWORD'],
        database=app.config['MYSQL_DB'],
        cursorclass=pymysql.cursors.DictCursor
    )

# Decorators
def is_logged_in(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if 'logged_in' in session:
            return f(*args, **kwargs)
        else:
            return redirect(url_for('login'))
    return wrap

def not_logged_in(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if 'logged_in' in session:
            return redirect(url_for('index'))
        else:
            return f(*args, **kwargs)
    return wrap

def is_admin_logged_in(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if 'admin_logged_in' in session:
            return f(*args, **kwargs)
        else:
            return redirect(url_for('admin_login'))
    return wrap

def not_admin_logged_in(f):
    @wraps(f)
    def wrap(*args, **kwargs):
        if 'admin_logged_in' in session:
            return redirect(url_for('admin'))
        else:
            return f(*args, **kwargs)
    return wrap

def wrappers(func, *args, **kwargs):
    def wrapped():
        return func(*args, **kwargs)
    return wrapped

def content_based_filtering(product_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM products WHERE id=%s", (product_id,))
            data = cur.fetchone()
            if not data:
                return ''
            
            data_cat = data['category']
            print('Showing result for Product Id: ' + str(product_id))
            
            cur.execute("SELECT * FROM products WHERE category=%s", (data_cat,))
            cat_product = cur.fetchall()
            category_matched = len(cat_product)
            print('Total product matched: ' + str(category_matched))
            
            cur.execute("SELECT * FROM product_level WHERE product_id=%s", (product_id,))
            id_level = cur.fetchone()
            
            if not id_level:
                return ''
                
            recommend_id = []
            cate_level = ['v_shape', 'polo', 'clean_text', 'design', 'leather', 'color', 'formal', 'converse', 'loafer', 'hook', 'chain']
            
            for product_f in cat_product:
                cur.execute("SELECT * FROM product_level WHERE product_id=%s", (product_f['id'],))
                f_level = cur.fetchone()
                if not f_level:
                    continue
                    
                match_score = 0
                if f_level['product_id'] != int(product_id):
                    for cat_level in cate_level:
                        if f_level.get(cat_level) == id_level.get(cat_level):
                            match_score += 1
                    if match_score == 11:
                        recommend_id.append(f_level['product_id'])
                        
            print('Total recommendation found: ' + str(recommend_id))
            
            if recommend_id:
                placeholders = ','.join((str(n) for n in recommend_id))
                query = 'SELECT * FROM products WHERE id IN (%s)' % placeholders
                cur.execute(query)
                recommend_list = cur.fetchall()
                return recommend_list, recommend_id, category_matched, product_id
            else:
                return ''
    except Exception as e:
        print(f"Error in content_based_filtering: {e}")
        return ''
    finally:
        conn.close()

# Forms
class LoginForm(Form):
    username = StringField('', [validators.length(min=1)],
                           render_kw={'autofocus': True, 'placeholder': 'Username'})
    password = PasswordField('', [validators.length(min=3)],
                             render_kw={'placeholder': 'Password'})

class RegisterForm(Form):
    name = StringField('', [validators.length(min=3, max=50)],
                       render_kw={'autofocus': True, 'placeholder': 'Full Name'})
    username = StringField('', [validators.length(min=3, max=25)], render_kw={'placeholder': 'Username'})
    email = EmailField('', [validators.DataRequired(), validators.Email(), validators.length(min=4, max=25)],
                       render_kw={'placeholder': 'Email'})
    password = PasswordField('', [validators.length(min=3)],
                             render_kw={'placeholder': 'Password'})
    mobile = StringField('', [validators.length(min=11, max=15)], render_kw={'placeholder': 'Mobile'})

class OrderForm(Form):
    name = StringField('', [validators.length(min=1), validators.DataRequired()],
                       render_kw={'autofocus': True, 'placeholder': 'Full Name'})
    mobile_num = StringField('', [validators.length(min=1), validators.DataRequired()],
                             render_kw={'autofocus': True, 'placeholder': 'Mobile'})
    quantity = SelectField('', [validators.DataRequired()],
                           choices=[('1', '1'), ('2', '2'), ('3', '3'), ('4', '4'), ('5', '5')])
    order_place = StringField('', [validators.length(min=1), validators.DataRequired()],
                              render_kw={'placeholder': 'Order Place'})

class MessageForm(Form):
    body = StringField('', [validators.length(min=1)], render_kw={'autofocus': True})

class UpdateRegisterForm(Form):
    name = StringField('Full Name', [validators.length(min=3, max=50)],
                       render_kw={'autofocus': True, 'placeholder': 'Full Name'})
    email = EmailField('Email', [validators.DataRequired(), validators.Email(), validators.length(min=4, max=25)],
                       render_kw={'placeholder': 'Email'})
    password = PasswordField('Password', [validators.length(min=3)],
                             render_kw={'placeholder': 'Password'})
    mobile = StringField('Mobile', [validators.length(min=11, max=15)], render_kw={'placeholder': 'Mobile'})

class DeveloperForm(Form):
    id = StringField('', [validators.length(min=1)],
                     render_kw={'placeholder': 'Input a product id...'})

# Routes
@app.route('/')
def index():
    form = OrderForm(request.form)
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM products WHERE category='tshirt' ORDER BY RAND() LIMIT 4")
            tshirt = cur.fetchall()
            cur.execute("SELECT * FROM products WHERE category='wallet' ORDER BY RAND() LIMIT 4")
            wallet = cur.fetchall()
            cur.execute("SELECT * FROM products WHERE category='belt' ORDER BY RAND() LIMIT 4")
            belt = cur.fetchall()
            cur.execute("SELECT * FROM products WHERE category='shoes' ORDER BY RAND() LIMIT 4")
            shoes = cur.fetchall()
        return render_template('home.html', tshirt=tshirt, wallet=wallet, belt=belt, shoes=shoes, form=form)
    except Exception as e:
        flash('Error loading products', 'danger')
        print(f"Error: {e}")
        return render_template('home.html', tshirt=[], wallet=[], belt=[], shoes=[], form=form)
    finally:
        conn.close()

@app.route('/login', methods=['GET', 'POST'])
@not_logged_in
def login():
    form = LoginForm(request.form)
    if request.method == 'POST' and form.validate():
        username = form.username.data
        password_candidate = form.password.data

        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM users WHERE username=%s", (username,))
                data = cur.fetchone()
                if data:
                    password = data['password']
                    uid = data['id']
                    name = data['name']

                    if sha256_crypt.verify(password_candidate, password):
                        session['logged_in'] = True
                        session['uid'] = uid
                        session['s_name'] = name
                        cur.execute("UPDATE users SET online='1' WHERE id=%s", (uid,))
                        conn.commit()
                        return redirect(url_for('index'))
                    else:
                        flash('Incorrect password', 'danger')
                else:
                    flash('Username not found', 'danger')
        except Exception as e:
            flash('Database error', 'danger')
            print(f"Error: {e}")
        finally:
            conn.close()
    return render_template('login.html', form=form)

@app.route('/out')
def logout():
    if 'uid' in session:
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                uid = session['uid']
                cur.execute("UPDATE users SET online='0' WHERE id=%s", (uid,))
                conn.commit()
        except Exception as e:
            print(f"Error during logout: {e}")
        finally:
            conn.close()
        session.clear()
        flash('You are logged out', 'success')
    return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
@not_logged_in
def register():
    form = RegisterForm(request.form)
    if request.method == 'POST' and form.validate():
        name = form.name.data
        email = form.email.data
        username = form.username.data
        password = sha256_crypt.encrypt(str(form.password.data))
        mobile = form.mobile.data

        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("INSERT INTO users(name, email, username, password, mobile) VALUES(%s, %s, %s, %s, %s)",
                            (name, email, username, password, mobile))
                conn.commit()
                flash('You are now registered and can login', 'success')
                return redirect(url_for('index'))
        except Exception as e:
            flash('Error creating account', 'danger')
            print(f"Error: {e}")
        finally:
            conn.close()
    return render_template('register.html', form=form)

@app.route('/tshirt', methods=['GET', 'POST'])
def tshirt():
    form = OrderForm(request.form)
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM products WHERE category='tshirt' ORDER BY id ASC")
            products = cur.fetchall()
            
            if request.method == 'POST' and form.validate():
                name = form.name.data
                mobile = form.mobile_num.data
                order_place = form.order_place.data
                quantity = form.quantity.data
                pid = request.args.get('order')
                
                if not pid:
                    flash('Product ID missing', 'danger')
                    return render_template('tshirt.html', tshirt=products, form=form)
                
                now = datetime.datetime.now()
                week = datetime.timedelta(days=7)
                delivery_date = now + week
                now_time = delivery_date.strftime("%y-%m-%d %H:%M:%S")
                
                if 'uid' in session:
                    uid = session['uid']
                    cur.execute("INSERT INTO orders(uid, pid, ofname, mobile, oplace, quantity, ddate) VALUES(%s, %s, %s, %s, %s, %s, %s)",
                                (uid, pid, name, mobile, order_place, quantity, now_time))
                else:
                    cur.execute("INSERT INTO orders(pid, ofname, mobile, oplace, quantity, ddate) VALUES(%s, %s, %s, %s, %s, %s)",
                                (pid, name, mobile, order_place, quantity, now_time))
                conn.commit()
                flash('Order successful', 'success')
                return render_template('tshirt.html', tshirt=products, form=form)
            
            if 'view' in request.args:
                product_id = request.args['view']
                cur.execute("SELECT * FROM products WHERE id=%s", (product_id,))
                product = cur.fetchall()
                x = content_based_filtering(product_id)
                
                if 'uid' in session:
                    uid = session['uid']
                    cur.execute("SELECT * FROM product_view WHERE user_id=%s AND product_id=%s", (uid, product_id))
                    result = cur.fetchall()
                    if result:
                        now = datetime.datetime.now()
                        now_time = now.strftime("%y-%m-%d %H:%M:%S")
                        cur.execute("UPDATE product_view SET date=%s WHERE user_id=%s AND product_id=%s",
                                    (now_time, uid, product_id))
                    else:
                        cur.execute("INSERT INTO product_view(user_id, product_id) VALUES(%s, %s)", (uid, product_id))
                    conn.commit()
                return render_template('view_product.html', x=x, tshirts=product)
            elif 'order' in request.args:
                product_id = request.args['order']
                cur.execute("SELECT * FROM products WHERE id=%s", (product_id,))
                product = cur.fetchall()
                x = content_based_filtering(product_id)
                return render_template('order_product.html', x=x, tshirts=product, form=form)
            
            return render_template('tshirt.html', tshirt=products, form=form)
    except Exception as e:
        flash('Error loading products', 'danger')
        print(f"Error: {e}")
        return render_template('tshirt.html', tshirt=[], form=form)
    finally:
        conn.close()

# Similar routes for wallet, belt, shoes (you can copy the pattern from tshirt route)
@app.route('/wallet', methods=['GET', 'POST'])
def wallet():
    form = OrderForm(request.form)
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM products WHERE category='wallet' ORDER BY id ASC")
            products = cur.fetchall()
            
            if request.method == 'POST' and form.validate():
                # Similar order processing as tshirt route
                name = form.name.data
                mobile = form.mobile_num.data
                order_place = form.order_place.data
                quantity = form.quantity.data
                pid = request.args.get('order')
                
                if not pid:
                    flash('Product ID missing', 'danger')
                    return render_template('wallet.html', wallet=products, form=form)
                
                now = datetime.datetime.now()
                week = datetime.timedelta(days=7)
                delivery_date = now + week
                now_time = delivery_date.strftime("%y-%m-%d %H:%M:%S")
                
                if 'uid' in session:
                    uid = session['uid']
                    cur.execute("INSERT INTO orders(uid, pid, ofname, mobile, oplace, quantity, ddate) VALUES(%s, %s, %s, %s, %s, %s, %s)",
                                (uid, pid, name, mobile, order_place, quantity, now_time))
                else:
                    cur.execute("INSERT INTO orders(pid, ofname, mobile, oplace, quantity, ddate) VALUES(%s, %s, %s, %s, %s, %s)",
                                (pid, name, mobile, order_place, quantity, now_time))
                conn.commit()
                flash('Order successful', 'success')
                return render_template('wallet.html', wallet=products, form=form)
            
            if 'view' in request.args:
                product_id = request.args['view']
                cur.execute("SELECT * FROM products WHERE id=%s", (product_id,))
                product = cur.fetchall()
                x = content_based_filtering(product_id)
                return render_template('view_product.html', x=x, tshirts=product)
            elif 'order' in request.args:
                product_id = request.args['order']
                cur.execute("SELECT * FROM products WHERE id=%s", (product_id,))
                product = cur.fetchall()
                x = content_based_filtering(product_id)
                return render_template('order_product.html', x=x, tshirts=product, form=form)
            
            return render_template('wallet.html', wallet=products, form=form)
    except Exception as e:
        flash('Error loading products', 'danger')
        print(f"Error: {e}")
        return render_template('wallet.html', wallet=[], form=form)
    finally:
        conn.close()

@app.route('/admin_login', methods=['GET', 'POST'])
@not_admin_logged_in
def admin_login():
    if request.method == 'POST':
        username = request.form['email']
        password_candidate = request.form['password']

        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM admin WHERE email=%s", (username,))
                data = cur.fetchone()
                if data:
                    password = data['password']
                    uid = data['id']
                    name = data['firstName']

                    if sha256_crypt.verify(password_candidate, password):
                        session['admin_logged_in'] = True
                        session['admin_uid'] = uid
                        session['admin_name'] = name
                        return redirect(url_for('admin'))
                    else:
                        flash('Incorrect password', 'danger')
                else:
                    flash('Username not found', 'danger')
        except Exception as e:
            flash('Database error', 'danger')
            print(f"Error: {e}")
        finally:
            conn.close()
    return render_template('pages/login.html')

@app.route('/admin_out')
def admin_logout():
    if 'admin_logged_in' in session:
        session.clear()
        return redirect(url_for('admin_login'))
    return redirect(url_for('admin'))

@app.route('/admin')
@is_admin_logged_in
def admin():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM products")
            products = cur.fetchall()
            num_rows = len(products)
            
            cur.execute("SELECT * FROM orders")
            orders = cur.fetchall()
            order_rows = len(orders)
            
            cur.execute("SELECT * FROM users")
            users = cur.fetchall()
            users_rows = len(users)
            
        return render_template('pages/index.html', result=products, row=num_rows, order_rows=order_rows, users_rows=users_rows)
    except Exception as e:
        flash('Error loading admin data', 'danger')
        print(f"Error: {e}")
        return render_template('pages/index.html', result=[], row=0, order_rows=0, users_rows=0)
    finally:
        conn.close()

# Add other routes similarly...

@app.route('/search', methods=['GET', 'POST'])
def search():
    form = OrderForm(request.form)
    if 'q' in request.args:
        q = request.args['q']
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                query_string = "SELECT * FROM products WHERE pName LIKE %s ORDER BY id ASC"
                cur.execute(query_string, ('%' + q + '%',))
                products = cur.fetchall()
            flash('Showing result for: ' + q, 'success')
            return render_template('search.html', products=products, form=form)
        except Exception as e:
            flash('Search error', 'danger')
            print(f"Error: {e}")
            return render_template('search.html', products=[], form=form)
        finally:
            conn.close()
    else:
        return render_template('search.html', products=[], form=form)

if __name__ == '__main__':
    app.run(debug=True)