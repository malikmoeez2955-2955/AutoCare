from flask import Flask, request, jsonify, render_template, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get('AUTOCARE_DATA_DIR', BASE_DIR)
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, 'autocare.db')
app = Flask(__name__)
app.secret_key = os.environ.get('AUTOCARE_SECRET', 'autocare-local-dev-key-change-before-deploy')
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')

@app.get('/manifest.webmanifest')
def pwa_manifest():
    return send_from_directory(BASE_DIR, 'manifest.webmanifest', mimetype='application/manifest+json')

@app.get('/service-worker.js')
def pwa_service_worker():
    response = send_from_directory(os.path.join(BASE_DIR, 'static'), 'service-worker.js', mimetype='application/javascript')
    response.headers['Service-Worker-Allowed'] = '/'
    response.headers['Cache-Control'] = 'no-cache'
    return response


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
    if alert_mode not in ['notification','alarm_notification','alarm']:return jsonify(error='Choose notification or alarm.'),400
    import re
    if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',due_time):return jsonify(error='Enter a valid reminder time.'),400
    with db() as con:
        cur=con.execute('INSERT INTO reminders(vehicle_id,title,due_date,due_time,alert_mode,status) VALUES(?,?,?,?,?,?)',
                        (vid,title,due_date,due_time,('alarm_notification' if alert_mode=='alarm' else alert_mode),'Pending'))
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


@app.post('/api/chatbot')
def chatbot():
    user_id, err = require_user()
    if err: return err
    data = request.get_json(silent=True) or {}
    question = (data.get('message') or '').strip()
    if not question: return jsonify(error='Please type a question.'), 400
    if len(question) > 2000: return jsonify(error='Please keep your message under 2000 characters.'), 400
    q = question.lower().replace('’', "'")
    with db() as con:
        my_vehicles = con.execute('SELECT brand,model,vehicle_type,year FROM vehicles WHERE user_id=? ORDER BY id DESC',(user_id,)).fetchall()
        totals = con.execute("""SELECT (SELECT COUNT(*) FROM vehicles WHERE user_id=?) vehicle_count,
          (SELECT COUNT(*) FROM reminders r JOIN vehicles v ON v.id=r.vehicle_id WHERE v.user_id=? AND r.status='Pending') pending_count,
          (SELECT COALESCE(SUM(e.amount),0) FROM expenses e JOIN vehicles v ON v.id=e.vehicle_id WHERE v.user_id=?) expense_total,
          (SELECT COALESCE(SUM(m.cost),0) FROM maintenance m JOIN vehicles v ON v.id=m.vehicle_id WHERE v.user_id=?) maintenance_total""",(user_id,user_id,user_id,user_id)).fetchone()
    vehicles_text = ', '.join(f"{v['brand']} {v['model']} ({v['vehicle_type']}{', '+str(v['year']) if v['year'] else ''})" for v in my_vehicles) or 'no vehicles added yet'
    import re
    def has(*terms): return any(t in q for t in terms)
    def reply(text, topic='general'): return jsonify(answer=text, language='english', mode='AutoCare Copilot', topic=topic)
    if re.search(r'\b(hi|hello|hey|good morning|good afternoon|good evening|salam|assalam)\b', q):
        return reply('Hello! I’m AutoCare Copilot. What would you like to work through today? I can help diagnose common vehicle symptoms, plan maintenance, understand running costs, or guide you through the AutoCare features.')
    if has('thank you','thanks','appreciate it'):
        return reply('You’re welcome. If you share the vehicle model and any symptoms, I can make the next answer more specific.')
    if has('my records','my garage','my vehicles','account summary','summarize my','summary of my'):
        return reply(f"Here is your current AutoCare summary:\n\n• Vehicles: {totals['vehicle_count']}\n• Pending reminders: {totals['pending_count']}\n• Recorded expenses: PKR {totals['expense_total']:,.0f}\n• Maintenance spending: PKR {totals['maintenance_total']:,.0f}\n• Vehicles on file: {vehicles_text}\n\nThese figures are based on the records saved in your account.",'account')
    if has('brake','brakes','braking','brake pedal'):
        return reply('Braking problems should be treated as safety-critical. If the pedal or lever feels soft, braking distance increases, the vehicle pulls to one side, a warning light appears, or you hear grinding, stop somewhere safe and arrange a professional inspection. Do not continue driving to “test” the brakes. A mechanic should check the pads or shoes, discs or drums, fluid level, leaks and hydraulic system.','brakes')
    if has('tyre','tire','tread','tyre pressure','tire pressure','puncture'):
        return reply('For tyre care, use the pressure listed on the driver-door label or in the owner’s manual, and check it when the tyres are cold. Inspect tread depth, cracks, bulges and uneven wear. A bulge or exposed cord needs prompt professional attention. The maximum pressure printed on a tyre is not necessarily the correct everyday setting.','tyres')
    if has('engine oil','oil change','oil grade','lubricant','oil viscosity'):
        return reply('Choose engine oil using the exact viscosity and specification in the owner’s manual; do not select it by brand alone. Change intervals depend on the engine, oil specification, age and driving conditions. Check the level on level ground using the procedure in the manual. If the oil-pressure warning appears while the engine is running, stop safely and switch the engine off.','engine oil')
    if has('battery','won’t start','wont start','not starting','no start','clicking','starter motor','dead battery'):
        return reply('Let’s narrow down the starting problem. Do the dashboard lights come on normally? Do you hear a rapid clicking sound, one click, or no sound at all? Dim lights can point towards a weak battery or connection, while a single click can have several causes. Avoid shorting terminals or bypassing wiring. Have the battery, terminals and charging system tested safely.','starting')
    if has('overheat','overheating','temperature warning','hot engine','radiator','coolant'):
        return reply('If the temperature warning appears or steam is visible, pull over safely, switch the engine off and let it cool. Never open a hot radiator or coolant cap. Once cool, arrange an inspection for coolant leaks, the cooling fan, thermostat, radiator and coolant level. Continuing to drive while overheating can cause severe engine damage.','cooling')
    if has('fuel average','fuel economy','mileage','fuel consumption','km per litre','km/l','poor average','low mileage'):
        return reply('To measure fuel economy accurately, fill the tank consistently, reset the trip meter, then record the distance and litres used at the next fill. Divide kilometres travelled by litres consumed for km/L. Keep tyre pressure correct, maintain the air filter and spark plugs as specified, remove unnecessary load, and avoid long idling. Compare results over several fills rather than one trip.','fuel economy')
    if has('smoke','burning smell','smell of fuel','fire','flames'):
        return reply('If you notice smoke, flames or a strong burning or fuel smell, stop in a safe place, switch the engine off, move away from the vehicle and keep others clear. Do not touch hot or electrical components. Contact local emergency services if there is fire, a fuel leak or immediate danger.','urgent safety')
    if has('chain','sprocket'):
        return reply('For a motorcycle chain, follow the owner’s manual for slack and lubrication intervals. Check for stiff links, rust, damaged rollers and uneven adjustment. A chain that is too tight or too loose can be dangerous; have the chain, sprockets and wheel alignment inspected together.','motorcycle')
    if has('air conditioning','air conditioner','car ac','ac not cooling','ac cooling'):
        return reply('Weak air-conditioning can be caused by a dirty cabin filter, poor condenser airflow, a cooling-fan issue or a refrigerant-system fault. Note whether airflow is weak or strong but warm; that distinction helps narrow it down. Refrigerant handling and leak testing should be done by a qualified AC technician.','air conditioning')
    if has('noise','knocking','rattling','squealing','grinding','vibration','shaking'):
        return reply('A new noise or vibration is worth checking rather than guessing at. Note when it happens: while idling, accelerating, braking, turning, or at a particular speed. Also note where it seems to come from and whether any warning light is on. If the noise is severe, steering or braking feels different, or a warning light flashes, stop safely and arrange inspection.','diagnostics')
    if has('clutch','gear shifting','gearbox','transmission','gear not'):
        return reply('For clutch or gear-shifting trouble, note whether gears are difficult to select, the clutch pedal feels different, the engine speed rises without matching acceleration, or there is a leak or unusual noise. Avoid forcing the gear lever. A technician should inspect the clutch actuation, fluid where applicable, linkage and transmission.','transmission')
    if has('maintenance','service schedule','checklist','routine service','preventive'):
        return reply('A practical routine checklist:\n\n1. Engine oil and filters — follow the manufacturer’s interval and specification.\n2. Tyres — pressure, tread, damage and uneven wear.\n3. Brakes — pedal or lever feel, pads or shoes, discs or drums and leaks.\n4. Battery and charging — secure connections and warning signs.\n5. Lights, indicators, horn and wipers.\n6. Coolant and visible leaks — only inspect the cooling system when it is cool.\n7. Drive belt, chain or other model-specific items — follow the manual.\n\nThe correct schedule depends on the exact make, model, year and usage.','maintenance')
    if has('reminder','alarm','notification'):
        return reply('Open Reminders, select the vehicle, enter a title, and choose the due date and time. Select “Alarm sound + on-screen alert” if you want the in-page alarm. Then use the alert setup button and allow browser notifications. Keep the AutoCare tab open and the device awake. Browser notifications and sound can be blocked by browser permissions, and this local site cannot guarantee alerts after the browser is closed.','reminders')
    if has('expense','cost','spending','budget','compare','comparison'):
        return reply('Use Expenses for fuel, parts, insurance, registration, parking and other ownership costs. Use Maintenance for service jobs and their costs. Vehicle Comparison combines the specifications you entered with recorded fuel, maintenance and other expenses. For a fair comparison, record costs over the same time period and make sure each vehicle has similar data coverage.','costs')
    if has('add vehicle','add a car','add a bike','register vehicle','vehicle category'):
        return reply('Go to My Vehicles and add a vehicle. Choose Car, Bike, Rickshaw or Truck, then enter its brand and model. Add the year and specifications where known. Once saved, you can attach maintenance records, expenses and reminders to that vehicle.','app help')
    if has('buy','purchase','which car','which bike','recommend a car','recommend a bike'):
        return reply('I can help you compare options, but I need the context first: your budget, intended use, new or used preference, and the models you are considering. I can then compare practical factors such as reliability history, fuel economy, parts availability, safety equipment and expected maintenance.','buying guidance')
    return reply('I’m following what you’re asking, but I need a little more context to give you a useful answer instead of guessing. If it is a vehicle issue, tell me the make, model, year, what you noticed, and when it happens. If it is about AutoCare, tell me which screen or feature you are using. I can provide practical guidance across maintenance, common symptoms, running costs and the app’s features.','clarification')

if __name__=='__main__': app.run(host='127.0.0.1',port=5050,debug=False)
