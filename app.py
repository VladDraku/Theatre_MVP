from flask import Flask, render_template, request, redirect, url_for, session, flash
import pymysql

app = Flask(__name__)
app.secret_key = 'theatre_secret_key_2026'

def get_db():
    return pymysql.connect(
        host='127.0.0.1',
        user='root',
        password='',
        database='theatredb',
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )

@app.route('/')
def index():
    if 'user_id' in session:
        if session.get('role_id') == 1:
            return redirect(url_for('admin_panel'))
        return redirect(url_for('cabinet'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_val = request.form['login']
        password_val = request.form['password']
        conn = get_db()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM users WHERE login=%s AND password_hash=%s", (login_val, password_val))
            user = cursor.fetchone()
        conn.close()
        if user:
            session['user_id'] = user['id']
            session['full_name'] = user['full_name']
            session['email'] = user['email']
            session['role_id'] = user['role_id']
            return redirect(url_for('admin_panel' if user['role_id'] == 1 else 'cabinet'))
        flash('Неверный логин или пароль')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        conn = get_db()
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO users (login, password_hash, full_name, phone, email, role_id) VALUES (%s, %s, %s, %s, %s, 2)",
                (request.form['login'], request.form['password'], request.form['full_name'], request.form['phone'], request.form['email'])
            )
        conn.commit()
        conn.close()
        flash('Регистрация успешна! Войдите в систему.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/cabinet', methods=['GET', 'POST'])
def cabinet():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    conn = get_db()
    if request.method == 'POST':
        perf_id = request.form['performance_id']
        seat_id = request.form['seat_id']
        pay_id = request.form['payment_method_id']
        with conn.cursor() as cursor:
            cursor.execute("SELECT base_price FROM performance WHERE id=%s", (perf_id,))
            price = cursor.fetchone()['base_price']
            cursor.execute(
                "INSERT INTO orders (buyer_user_id, email_to, payment_method_id, payment_status, total_amount) VALUES (%s, %s, %s, 'pending', %s)",
                (session['user_id'], session['email'], pay_id, price)
            )
            order_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO ticket (performance_id, seat_id, order_id, status, price) VALUES (%s, %s, %s, 'reserved', %s)",
                (perf_id, seat_id, order_id, price)
            )
        conn.commit()
        flash('Заявка на бронирование билета успешно создана!')
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT p.id, pr.title, h.name AS hall_name, p.starts_at, p.base_price 
            FROM performance p 
            JOIN production pr ON p.production_id = pr.id 
            JOIN hall h ON p.hall_id = h.id
        """)
        performances = cursor.fetchall()
        cursor.execute("SELECT s.id, h.name AS hall_name, s.row_number, s.seat_number FROM seat s JOIN hall h ON s.hall_id = h.id")
        seats = cursor.fetchall()
        cursor.execute("SELECT * FROM payment_method")
        methods = cursor.fetchall()
        cursor.execute("""
            SELECT o.id, pr.title, p.starts_at, s.row_number, s.seat_number, o.total_amount, o.payment_status
            FROM orders o
            JOIN ticket t ON t.order_id = o.id
            JOIN performance p ON t.performance_id = p.id
            JOIN production pr ON p.production_id = pr.id
            JOIN seat s ON t.seat_id = s.id
            WHERE o.buyer_user_id = %s
            ORDER BY o.id DESC
        """, (session['user_id'],))
        my_orders = cursor.fetchall()
    conn.close()
    return render_template('cabinet.html', performances=performances, seats=seats, methods=methods, orders=my_orders)

@app.route('/admin', methods=['GET', 'POST'])
def admin_panel():
    if session.get('role_id') != 1:
        return redirect(url_for('login'))
    conn = get_db()
    if request.method == 'POST':
        order_id = request.form['order_id']
        new_status = request.form['status']
        with conn.cursor() as cursor:
            cursor.execute("UPDATE orders SET payment_status=%s WHERE id=%s", (new_status, order_id))
            if new_status == 'paid':
                cursor.execute("UPDATE ticket SET status='sold' WHERE order_id=%s", (order_id,))
        conn.commit()
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT o.id, u.full_name, u.phone, pr.title, p.starts_at, s.row_number, s.seat_number, o.total_amount, o.payment_status
            FROM orders o
            JOIN users u ON o.buyer_user_id = u.id
            JOIN ticket t ON t.order_id = o.id
            JOIN performance p ON t.performance_id = p.id
            JOIN production pr ON p.production_id = pr.id
            JOIN seat s ON t.seat_id = s.id
            ORDER BY o.id DESC
        """)
        all_orders = cursor.fetchall()
    conn.close()
    return render_template('admin.html', orders=all_orders)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)
