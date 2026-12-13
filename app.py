from flask import Flask, request, jsonify, render_template, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'autocare.db')
app = Flask(__name__)
app.secret_key = os.environ.get('AUTOCARE_SECRET', 'autocare-local-dev-key-change-before-deploy')
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.environ.get('RENDER', '') == 'true')

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    return con

def init_db():
    with db() as con:
        con.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS vehicles(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, vehicle_type TEXT NOT NULL DEFAULT 'Car',
          brand TEXT NOT NULL, model TEXT NOT NULL, year INTEGER, engine_capacity TEXT DEFAULT '', horsepower TEXT DEFAULT '',
          transmission TEXT DEFAULT '', fuel_type TEXT DEFAULT '', fuel_economy TEXT DEFAULT '',
          FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS maintenance(
          id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id INTEGER NOT NULL, service_type TEXT NOT NULL,
          service_date TEXT NOT NULL, cost REAL NOT NULL, notes TEXT DEFAULT '',
          FOREIGN KEY(vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS expenses(
          id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id INTEGER NOT NULL, category TEXT NOT NULL,
          amount REAL NOT NULL, expense_date TEXT NOT NULL, notes TEXT DEFAULT '',
          FOREIGN KEY(vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS reminders(
          id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id INTEGER NOT NULL, title TEXT NOT NULL,
          due_date TEXT NOT NULL, due_time TEXT NOT NULL DEFAULT '09:00',
          alert_mode TEXT NOT NULL DEFAULT 'notification', status TEXT DEFAULT 'Pending',
          FOREIGN KEY(vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS fuel_records(
          id INTEGER PRIMARY KEY AUTOINCREMENT, vehicle_id INTEGER NOT NULL, litres REAL NOT NULL,
          price REAL NOT NULL, fuel_date TEXT NOT NULL, odometer REAL DEFAULT 0,
          FOREIGN KEY(vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE);
        ''')
        cols = [r['name'] for r in con.execute('PRAGMA table_info(vehicles)').fetchall()]
        if 'vehicle_type' not in cols:
            con.execute("ALTER TABLE vehicles ADD COLUMN vehicle_type TEXT NOT NULL DEFAULT 'Car'")
        for col in ['engine_capacity','horsepower','transmission','fuel_type','fuel_economy']:
            if col not in cols:
                con.execute(f'ALTER TABLE vehicles ADD COLUMN {col} TEXT DEFAULT \'\'')
        reminder_cols = [r['name'] for r in con.execute('PRAGMA table_info(reminders)').fetchall()]
        if 'due_time' not in reminder_cols:
            con.execute("ALTER TABLE reminders ADD COLUMN due_time TEXT NOT NULL DEFAULT '09:00'")
        if 'alert_mode' not in reminder_cols:
            con.execute("ALTER TABLE reminders ADD COLUMN alert_mode TEXT NOT NULL DEFAULT 'notification'")
init_db()

def uid(): return session.get('user_id')
def owned_vehicle(vid, user_id):
    with db() as con: return con.execute('SELECT id FROM vehicles WHERE id=? AND user_id=?',(vid,user_id)).fetchone()
def require_user():
    if not uid(): return None, (jsonify(error='Please sign in to continue.'),401)
    return uid(), None

@app.get('/')
def home(): return render_template('index.html')
@app.get('/api/health')
def health(): return jsonify(ok=True, database='connected')
@app.get('/api/me')
def me():
    if not uid(): return jsonify(user=None)
    with db() as con: row=con.execute('SELECT id,name,email FROM users WHERE id=?',(uid(),)).fetchone()
    return jsonify(user=dict(row) if row else None)
@app.post('/api/register')
def register():
    d=request.get_json(silent=True) or {}; name=(d.get('name') or '').strip(); email=(d.get('email') or '').strip().lower(); password=d.get('password') or ''
    if not name or not email or len(password)<6: return jsonify(error='Enter your name, valid email and password of at least 6 characters.'),400
    try:
        with db() as con:
            cur=con.execute('INSERT INTO users(name,email,password_hash) VALUES(?,?,?)',(name,email,generate_password_hash(password)))
            session['user_id']=cur.lastrowid
        return jsonify(user={'id':cur.lastrowid,'name':name,'email':email}),201
    except sqlite3.IntegrityError: return jsonify(error='This email is already registered. Please sign in.'),409
@app.post('/api/login')
def login():
    d=request.get_json(silent=True) or {}; email=(d.get('email') or '').strip().lower(); password=d.get('password') or ''
    with db() as con: row=con.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    if not row or not check_password_hash(row['password_hash'],password): return jsonify(error='Email or password is incorrect.'),401
    session['user_id']=row['id']; return jsonify(user={'id':row['id'],'name':row['name'],'email':row['email']})
@app.post('/api/logout')
def logout(): session.clear(); return jsonify(ok=True)

@app.route('/api/vehicles',methods=['GET','POST'])
def vehicles():
    user_id,err=require_user()
    if err:return err
    if request.method=='GET':
        with db() as con: rows=con.execute('SELECT * FROM vehicles WHERE user_id=? ORDER BY id DESC',(user_id,)).fetchall()
        return jsonify(vehicles=[dict(r) for r in rows])
    d=request.get_json(silent=True) or {}; typ=(d.get('vehicle_type') or 'Car').strip()
    if typ not in ['Car','Bike','Rickshaw','Truck']: return jsonify(error='Choose Car, Bike, Rickshaw or Truck.'),400
    brand=(d.get('brand') or '').strip(); model=(d.get('model') or '').strip()
    if not brand or not model:return jsonify(error='Brand and model are required.'),400
    try: year=int(d['year']) if d.get('year') else None
    except ValueError:return jsonify(error='Model year must be a number.'),400
    with db() as con:
        cur=con.execute('''INSERT INTO vehicles(user_id,vehicle_type,brand,model,year,engine_capacity,horsepower,transmission,fuel_type,fuel_economy)
        VALUES(?,?,?,?,?,?,?,?,?,?)''',(user_id,typ,brand,model,year,*[(d.get(k) or '').strip() for k in ['engine_capacity','horsepower','transmission','fuel_type','fuel_economy']]))
        row=con.execute('SELECT * FROM vehicles WHERE id=?',(cur.lastrowid,)).fetchone()
    return jsonify(vehicle=dict(row)),201
@app.delete('/api/vehicles/<int:vid>')
def delete_vehicle(vid):
    user_id,err=require_user()
    if err:return err
    with db() as con: cur=con.execute('DELETE FROM vehicles WHERE id=? AND user_id=?',(vid,user_id))
    if not cur.rowcount:return jsonify(error='Vehicle not found.'),404
    return jsonify(ok=True)

def add_linked_record(table, columns, required):
    user_id,err=require_user()
    if err:return err
    d=request.get_json(silent=True) or {}
    try: vid=int(d.get('vehicle_id'))
    except (ValueError,TypeError):return jsonify(error='Select a vehicle.'),400
    if not owned_vehicle(vid,user_id):return jsonify(error='Vehicle not found.'),404
    if any(d.get(k) in (None,'') for k in required):return jsonify(error='Please complete all required fields.'),400
    try:
        vals=[d.get(k,'') for k in columns]
        with db() as con:
            cur=con.execute(f"INSERT INTO {table}(vehicle_id,{','.join(columns)}) VALUES(?,{','.join('?' for _ in columns)})",(vid,*vals))
        return jsonify(id=cur.lastrowid,ok=True),201
    except (ValueError,sqlite3.Error):return jsonify(error='Could not save the record. Check the entered values.'),400
@app.post('/api/maintenance')
def add_maintenance():return add_linked_record('maintenance',['service_type','service_date','cost','notes'],['service_type','service_date','cost'])
@app.post('/api/expenses')
def add_expense():return add_linked_record('expenses',['category','amount','expense_date','notes'],['category','amount','expense_date'])
@app.post('/api/reminders')
def add_reminder():
    user_id,err=require_user()
    if err:return err
    d=request.get_json(silent=True) or {}
    try: vid=int(d.get('vehicle_id'))
    except (ValueError,TypeError):return jsonify(error='Select a vehicle.'),400
    if not owned_vehicle(vid,user_id):return jsonify(error='Vehicle not found.'),404
    title=(d.get('title') or '').strip()
    due_date=(d.get('due_date') or '').strip()
    due_time=(d.get('due_time') or '09:00').strip()
    alert_mode=(d.get('alert_mode') or 'notification').strip()
    if not title or not due_date:return jsonify(error='Enter a reminder title and date.'),400
    if alert_mode not in ['notification','alarm']:return jsonify(error='Choose notification or alarm.'),400
    import re
    if not re.fullmatch(r'([01]\\d|2[0-3]):[0-5]\\d',due_time):return jsonify(error='Enter a valid reminder time.'),400
    with db() as con:
        cur=con.execute('INSERT INTO reminders(vehicle_id,title,due_date,due_time,alert_mode,status) VALUES(?,?,?,?,?,?)',
                        (vid,title,due_date,due_time,alert_mode,'Pending'))
    return jsonify(id=cur.lastrowid,ok=True),201
@app.patch('/api/reminders/<int:rid>')
def update_reminder(rid):
    user_id,err=require_user()
    if err:return err
    d=request.get_json(silent=True) or {}; status=d.get('status')
    if status not in ['Pending','Completed']:return jsonify(error='Invalid reminder status.'),400
    with db() as con:
        cur=con.execute("UPDATE reminders SET status=? WHERE id=? AND vehicle_id IN (SELECT id FROM vehicles WHERE user_id=?)",(status,rid,user_id))
    if not cur.rowcount:return jsonify(error='Reminder not found.'),404
    return jsonify(ok=True)
@app.delete('/api/records/<kind>/<int:rid>')
def delete_record(kind,rid):
    user_id,err=require_user()
    if err:return err
    tables={'expenses':'expenses','maintenance':'maintenance','reminders':'reminders'}
    if kind not in tables:return jsonify(error='Unknown record type.'),400
    with db() as con:
        cur=con.execute(f"DELETE FROM {tables[kind]} WHERE id=? AND vehicle_id IN (SELECT id FROM vehicles WHERE user_id=?)",(rid,user_id))
    if not cur.rowcount:return jsonify(error='Record not found.'),404
    return jsonify(ok=True)
@app.get('/api/records')
def get_records():
    user_id,err=require_user()
    if err:return err
    with db() as con:
        exp=con.execute('SELECT e.*,v.brand,v.model,v.vehicle_type FROM expenses e JOIN vehicles v ON v.id=e.vehicle_id WHERE v.user_id=? ORDER BY e.expense_date DESC,e.id DESC',(user_id,)).fetchall()
        maint=con.execute('SELECT m.*,v.brand,v.model,v.vehicle_type FROM maintenance m JOIN vehicles v ON v.id=m.vehicle_id WHERE v.user_id=? ORDER BY m.service_date DESC,m.id DESC',(user_id,)).fetchall()
        rem=con.execute('SELECT r.*,v.brand,v.model,v.vehicle_type FROM reminders r JOIN vehicles v ON v.id=r.vehicle_id WHERE v.user_id=? ORDER BY r.due_date,r.id',(user_id,)).fetchall()
    return jsonify(expenses=[dict(r) for r in exp],maintenance=[dict(r) for r in maint],reminders=[dict(r) for r in rem])
@app.get('/api/comparison')
def comparison():
    user_id,err=require_user()
    if err:return err
    with db() as con:
        rows=con.execute('''SELECT v.*,
          (SELECT SUM(amount) FROM expenses e WHERE e.vehicle_id=v.id AND lower(e.category)='fuel') fuel_total,
          (SELECT COUNT(*) FROM expenses e WHERE e.vehicle_id=v.id AND lower(e.category)='fuel') fuel_entries,
          (SELECT SUM(cost) FROM maintenance m WHERE m.vehicle_id=v.id) maintenance_total,
          (SELECT COUNT(*) FROM maintenance m WHERE m.vehicle_id=v.id) maintenance_entries,
          (SELECT SUM(amount) FROM expenses e WHERE e.vehicle_id=v.id AND lower(e.category)<>'fuel') other_total,
          (SELECT COUNT(*) FROM expenses e WHERE e.vehicle_id=v.id AND lower(e.category)<>'fuel') expense_entries
          FROM vehicles v WHERE v.user_id=? ORDER BY v.id''',(user_id,)).fetchall()
    return jsonify(vehicles=[dict(r) for r in rows])
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT', 5050)),debug=False)
