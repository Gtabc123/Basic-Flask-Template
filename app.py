from flask import *
import sys, os
import uuid
import logging
from datetime import date, timedelta
from interfaces.databaseinterface import Database
from interfaces.hashing import *
from werkzeug.utils import secure_filename

#---CONFIGURE APP---------------------------------------------------
app = Flask(__name__)
logging.basicConfig(filename='logs/flask.log', level=logging.INFO)
sys.tracebacklimit = 10

# Configure the upload folder and allowed file extensions
UPLOAD_FOLDER = os.path.join('static', 'images')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'development-only-change-this-key')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('FLASK_COOKIE_SECURE', '0') == '1'
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

# Function to check the file extension
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

DATABASE = Database("database/test.db", app.logger)

@app.after_request
def add_security_headers(response):
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    response.headers.setdefault('Content-Security-Policy', "default-src 'self' https://cdn.jsdelivr.net https://ajax.googleapis.com; img-src 'self' data:; script-src 'self' https://cdn.jsdelivr.net https://ajax.googleapis.com; style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'")
    return response

JETSKI_FLEET = [
    {'name': 'GTI SE 170', 'stock': 6, 'image': 'gti-se-170.png', 'slug': 'gti-se-170'},
    {'name': 'RXT-X 325', 'stock': 2, 'image': 'rxt-x-325.png', 'slug': 'rxt-x-325'},
    {'name': 'GTI 130', 'stock': 6, 'image': 'gti-130.png', 'slug': 'gti-130'},
    {'name': 'GTR 230', 'stock': 3, 'image': 'gtr-230.png', 'slug': 'gtr-230'}
]

JETSKI_LOCATIONS = [
    {
        'number': '01',
        'slug': 'dockside-marina',
        'name': 'Dockside Marina',
        'area': 'Brisbane, QLD',
        'image': 'docksidemarina.png',
        'address': 'Dockside Marina, Brisbane QLD',
        'description': 'Convenient river access for Brisbane outings and open-water adventures.',
        'fleet': [
            {'model': 'GTI SE 170', 'quantity': 3},
            {'model': 'GTI 130', 'quantity': 2},
            {'model': 'GTR 230', 'quantity': 1}
        ]
    },
    {
        'number': '02',
        'slug': 'runaway-bay-marina',
        'name': 'Runaway Bay Marina',
        'area': 'Gold Coast, QLD',
        'image': 'runawaybaymarina.png',
        'address': 'Runaway Bay Marina, Gold Coast QLD',
        'description': 'A great launch point for exploring the Broadwater and surrounding waterways.',
        'fleet': [
            {'model': 'RXT-X 325', 'quantity': 1},
            {'model': 'GTI 130', 'quantity': 3},
            {'model': 'GTR 230', 'quantity': 1},
            {'model': 'GTI SE 170', 'quantity': 1}
        ]
    },
    {
        'number': '03',
        'slug': 'scarborough-marina',
        'name': 'Scarborough Marina',
        'area': 'Moreton Bay, QLD',
        'image': 'scarboroughmarina.png',
        'address': 'Scarborough Marina, Moreton Bay QLD',
        'description': 'Perfect for island runs, bay day trips, and longer open-water rides.',
        'fleet': [
            {'model': 'GTI SE 170', 'quantity': 2},
            {'model': 'GTR 230', 'quantity': 1},
            {'model': 'RXT-X 325', 'quantity': 1},
            {'model': 'GTI 130', 'quantity': 1}
        ]
    }
]

DATABASE.ModifyQuery("""
    CREATE TABLE IF NOT EXISTS bookings (
        bookingid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        userid INTEGER NOT NULL,
        model TEXT NOT NULL,
        marina TEXT NOT NULL,
        duration TEXT NOT NULL,
        start_date DATE NOT NULL,
        end_date DATE NOT NULL,
        status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'out_on_hire', 'completed', 'cancelled')),
        created_at DATETIME DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY(userid) REFERENCES users(userid)
    )
""")
booking_columns = DATABASE.ViewQuery("PRAGMA table_info(bookings)") or []
if not any(column['name'] == 'status' for column in booking_columns):
    DATABASE.ModifyQuery("ALTER TABLE bookings ADD COLUMN status TEXT NOT NULL DEFAULT 'confirmed'")
DATABASE.ModifyQuery("DROP INDEX IF EXISTS one_booking_per_user")
DATABASE.ModifyQuery("DROP INDEX IF EXISTS one_active_booking_per_user")
DATABASE.ModifyQuery("""
    CREATE TABLE IF NOT EXISTS memberships (
        membershipid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        userid INTEGER NOT NULL UNIQUE,
        plan TEXT NOT NULL,
        price TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'cancelled')),
        starts_at DATE,
        ends_at DATE,
        created_at DATETIME DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY(userid) REFERENCES users(userid)
    )
""")

MEMBERSHIP_PLANS = [
    {
        'slug': 'explorer',
        'name': 'Explorer',
        'price': '$25',
        'period': 'per week',
        'description': 'A flexible membership for regular coastal rides.',
        'features': ['5 free-use days per year', 'Unlimited additional hire days', 'Safety support on every booking']
    },
    {
        'slug': 'ultimate',
        'name': 'Ultimate',
        'price': '$65',
        'period': 'per week',
        'description': 'More time on the water for committed riders.',
        'features': ['5 free-use days per month', 'Unlimited additional hire days', 'Priority access to the fleet']
    }
]

def active_membership(userid):
    memberships = DATABASE.ViewQuery(
        "SELECT * FROM memberships WHERE userid = ? AND status = 'active' "
        "AND (ends_at IS NULL OR ends_at >= ?) LIMIT 1",
        (userid, date.today().isoformat())
    )
    return memberships[0] if memberships else None

def location_capacity(location, model):
    for jetski in location['fleet']:
        if jetski['model'] == model:
            return jetski['quantity']
    return 0

def location_stock(location, model, start_date=None, end_date=None):
    capacity = location_capacity(location, model)
    if not capacity:
        return 0

    if start_date and end_date:
        bookings = DATABASE.ViewQuery(
            "SELECT COUNT(*) AS total FROM bookings WHERE model = ? AND marina = ? "
            "AND status != 'cancelled' AND start_date <= ? AND end_date >= ?",
            (model, location['slug'], end_date, start_date)
        )
    else:
        bookings = DATABASE.ViewQuery(
            "SELECT COUNT(*) AS total FROM bookings WHERE model = ? AND marina = ? "
            "AND status != 'cancelled' AND end_date >= ?",
            (model, location['slug'], date.today().isoformat())
        )

    booked = bookings[0]['total'] if bookings else 0
    return max(capacity - booked, 0)

def admin_inventory():
    inventory = []
    today = date.today().isoformat()
    for location in JETSKI_LOCATIONS:
        for jetski in location['fleet']:
            model = jetski['model']
            capacity = jetski['quantity']
            bookings = DATABASE.ViewQuery(
                "SELECT status, start_date, end_date FROM bookings "
                "WHERE model = ? AND marina = ? AND status != 'cancelled'",
                (model, location['slug'])
            ) or []
            reserved = sum(1 for booking in bookings if booking['start_date'] >= today)
            out_on_hire = sum(
                1 for booking in bookings
                if booking['status'] == 'out_on_hire'
                or (booking['status'] == 'confirmed' and booking['start_date'] <= today <= booking['end_date'])
            )
            inventory.append({
                'marina': location['name'],
                'model': model,
                'total': capacity,
                'available': location_stock(location, model),
                'reserved': reserved,
                'out_on_hire': out_on_hire
            })
    return inventory

def fleet_for_display():
    fleet = []
    for jetski in JETSKI_FLEET:
        stock = sum(location_stock(location, jetski['name']) for location in JETSKI_LOCATIONS)
        fleet.append({**jetski, 'stock': stock})
    return fleet

def locations_for_display():
    locations = []
    for location in JETSKI_LOCATIONS:
        locations.append({
            **location,
            'fleet': [
                {'model': jetski['model'], 'quantity': location_stock(location, jetski['model'])}
                for jetski in location['fleet']
            ]
        })
    return locations

#---VIEW FUNCTIONS----------------------------------------------------
@app.route('/logout')
def logout():
    app.logger.info("Log out")
    session.clear()
    return redirect('./')

@app.route('/admin', methods=["GET","POST"])
def admin():

    if 'permission' not in session:
        return redirect("./")
    else:
        if session['permission'] != 'admin':
            return redirect("./")

    results = DATABASE.ViewQuery("SELECT userid, firstname, lastname, email, permission, lastaccess, status, profilephoto FROM users")
    bookings = DATABASE.ViewQuery("""
         SELECT bookings.bookingid, users.email, bookings.model, bookings.marina,
             bookings.duration, bookings.start_date, bookings.end_date, bookings.status, bookings.created_at
        FROM bookings JOIN users ON users.userid = bookings.userid
        ORDER BY bookings.start_date, bookings.bookingid
    """)
    memberships = DATABASE.ViewQuery("""
        SELECT memberships.membershipid, users.email, memberships.plan,
               memberships.price, memberships.status, memberships.starts_at,
               memberships.ends_at, memberships.created_at
        FROM memberships JOIN users ON users.userid = memberships.userid
        ORDER BY memberships.created_at DESC
    """)

    if request.method == "POST":
        booking_action = request.form.get('booking_action')
        booking_id = request.form.get('bookingid')
        if booking_action in {'confirmed', 'out_on_hire', 'completed', 'cancelled'} and booking_id:
            DATABASE.ModifyQuery(
                "UPDATE bookings SET status = ? WHERE bookingid = ?",
                (booking_action, booking_id)
            )
            flash("Booking status updated.")
            return redirect(url_for('admin'))

        membership_action = request.form.get('membership_action')
        membership_id = request.form.get('membershipid')
        if membership_action in {'active', 'cancelled', 'pending'} and membership_id:
            starts_at = date.today().isoformat() if membership_action == 'active' else None
            DATABASE.ModifyQuery(
                "UPDATE memberships SET status = ?, starts_at = COALESCE(?, starts_at) WHERE membershipid = ?",
                (membership_action, starts_at, membership_id)
            )
            flash("Membership status updated.")
            return redirect(url_for('admin'))

        selectedusers = request.form.getlist("selectedusers")
        for userid in selectedusers:
            if int(userid) != 1:
                DATABASE.ModifyQuery("DELETE FROM users WHERE userid = ?", (userid,))
        return redirect("./admin")

    app.logger.info("Admin")
    return render_template("admin.html", results=results, bookings=bookings, inventory=admin_inventory(), memberships=memberships)

@app.route('/home')
def home():

    app.logger.info("Home")
    return render_template("home.html", jetskis=fleet_for_display(), locations=locations_for_display())

@app.route('/jetski-rental')
def jetski_rental():

    if 'userid' not in session:
        return redirect('./')

    app.logger.info("Jetski rental")
    return render_template("jetskirental.html")

@app.route('/jetski-booking/<model>', methods=["GET", "POST"])
def jetski_booking(model):

    if 'userid' not in session:
        return redirect('./')

    if not active_membership(session['userid']):
        flash("An active membership is required before you can book a jetski.")
        return redirect(url_for('membership'))

    jetski_models = {
        'gti-se-170': {'name': 'GTI SE 170', 'image': 'gti-se-170.png', 'description': 'A versatile all-rounder for relaxed cruising and confident open-water rides.'},
        'gti-130': {'name': 'GTI 130', 'image': 'gti-130.png', 'description': 'An approachable ride for easy cruising, first-timers, and family adventures.'},
        'gtr-230': {'name': 'GTR 230', 'image': 'gtr-230.png', 'description': 'A sporty performance ride for sharper turns, acceleration, and bigger thrills.'},
        'rxt-x-325': {'name': 'RXT-X 325', 'image': 'rxt-x-325.png', 'description': 'Our most powerful ride for experienced riders chasing maximum performance.'}
    }
    if model not in jetski_models:
        abort(404)

    model_details = jetski_models[model]
    model_name = model_details['name']
    booking_deadline = date.today() + timedelta(days=30)

    available_locations = [
        location for location in JETSKI_LOCATIONS
        if location_stock(location, model_name) > 0
    ]
    message = None

    if request.method == "POST":
        location_slug = request.form.get('location')
        hire_date = request.form.get('hire_date')
        selected_location = next(
            (location for location in available_locations if location['slug'] == location_slug),
            None
        )
        try:
            parsed_hire_date = date.fromisoformat(hire_date)
        except (TypeError, ValueError):
            parsed_hire_date = None

        if not selected_location:
            message = "That jetski is not available at the selected marina. Please choose another location."
        elif not parsed_hire_date or parsed_hire_date < date.today() or parsed_hire_date > booking_deadline:
            message = "Please choose a hire date between today and one month from now."
        elif location_stock(selected_location, model_name, hire_date, hire_date) < 1:
            message = "That jetski is already booked at the selected marina on that date. Please choose another date."
        else:
            DATABASE.ModifyQuery(
                "INSERT INTO bookings (userid, model, marina, duration, start_date, end_date) VALUES (?, ?, ?, ?, ?, ?)",
                (session['userid'], model_name, selected_location['slug'], request.form.get('duration'), hire_date, hire_date)
            )
            flash(f"Booking request received for the {model_name} at {selected_location['name']}.")
            return redirect(url_for('my_bookings'))

    return render_template(
        "jetskibooking.html",
        model=model_name,
        model_details=model_details,
        available_locations=available_locations,
        message=message,
        today=date.today().isoformat(),
        booking_deadline=booking_deadline.isoformat()
    )   

@app.route('/membership', methods=["GET", "POST"])
def membership():

    if 'userid' not in session:
        return redirect(url_for('login'))

    current = DATABASE.ViewQuery(
        "SELECT * FROM memberships WHERE userid = ? LIMIT 1",
        (session['userid'],)
    )
    message = None
    if request.method == "POST":
        plan_slug = request.form.get('plan')
        plan = next((plan for plan in MEMBERSHIP_PLANS if plan['slug'] == plan_slug), None)
        if not plan:
            message = "Please choose a valid membership plan."
        elif active_membership(session['userid']):
            message = "You already have an active membership."
        else:
            DATABASE.ModifyQuery(
                "INSERT INTO memberships (userid, plan, price, status) VALUES (?, ?, ?, 'pending') "
                "ON CONFLICT(userid) DO UPDATE SET plan = excluded.plan, price = excluded.price, status = 'pending'",
                (session['userid'], plan['name'], f"{plan['price']} {plan['period']}")
            )
            message = "Membership request saved. An administrator must activate it after payment is verified."
            current = DATABASE.ViewQuery("SELECT * FROM memberships WHERE userid = ? LIMIT 1", (session['userid'],))

    return render_template("membership.html", plans=MEMBERSHIP_PLANS, current=current[0] if current else None, message=message)

@app.route('/my-bookings')
def my_bookings():

    if 'userid' not in session:
        return redirect(url_for('login'))

    bookings = DATABASE.ViewQuery(
        "SELECT bookingid, model, marina, duration, start_date, end_date, created_at FROM bookings "
        "WHERE userid = ? ORDER BY start_date, bookingid",
        (session['userid'],)
    )
    marina_names = {location['slug']: location['name'] for location in JETSKI_LOCATIONS}
    model_images = {
        'GTI SE 170': 'gti-se-170.png',
        'GTI 130': 'gti-130.png',
        'GTR 230': 'gtr-230.png',
        'RXT-X 325': 'rxt-x-325.png'
    }
    for booking in bookings or []:
        booking['marina_name'] = marina_names.get(booking['marina'], booking['marina'])
        booking['image'] = model_images.get(booking['model'], 'gti-se-170.png')
        booking_date = date.fromisoformat(booking['start_date'])
        booking['month'] = booking_date.strftime('%b').upper()
        booking['day'] = booking_date.strftime('%d')

    return render_template("mybookings.html", bookings=bookings or [])

@app.route('/delete-booking/<int:bookingid>', methods=["POST"])
def delete_booking(bookingid):

    if 'userid' not in session:
        return redirect(url_for('login'))

    booking = DATABASE.ViewQuery(
        "SELECT bookingid FROM bookings WHERE bookingid = ? AND userid = ?",
        (bookingid, session['userid'])
    )
    if not booking:
        abort(404)

    DATABASE.ModifyQuery(
        "DELETE FROM bookings WHERE bookingid = ? AND userid = ?",
        (bookingid, session['userid'])
    )
    flash("Your booking has been deleted.")
    return redirect(url_for('my_bookings'))

@app.route('/signin', methods=["GET", "POST"])
@app.route('/login', methods=["GET", "POST"])
def login():
    app.logger.info("Login")

    if 'permission' in session:
        if session['permission'] == 'admin':
            return redirect("./admin")
        else:
            return redirect("./home")

    message = "Please login"
    if request.method == "POST":
        email = request.form['email']
        password = request.form['password']
        results = DATABASE.ViewQuery("SELECT * FROM users WHERE email = ?", (email,))
        if results:
            userdetails = results[0] #row in the user table (Python Dictionary)
            if check_password(userdetails['password'], password):
                message = "Login Successful"

                if needs_rehash(userdetails['password']):
                    DATABASE.ModifyQuery(
                        "UPDATE users SET password = ? WHERE userid = ?",
                        (hash_password(password), userdetails['userid'])
                    )

                session['permission'] = userdetails['permission']
                session['userid'] = userdetails['userid']
                session['name'] = userdetails['firstname'] + " " + userdetails['lastname']
                session['profilephoto'] = userdetails['profilephoto']

                if session['permission'] == 'admin':
                    return redirect('./admin')
                else:
                    return redirect('./home')
            else: 
                message = "Password incorrect"
        else:
            message = "User does not exist, email is incorrect!!"

    return render_template("login.html", message=message)

@app.route('/', methods=["GET"])
def public_home():
    return render_template("home.html", jetskis=JETSKI_FLEET, locations=JETSKI_LOCATIONS)

@app.route('/register', methods=['GET','POST'])
def register():
    app.logger.info("Register")
    message = "Please register"
    if request.method == "POST":

        firstname = request.form['fname']
        lastname = request.form['lname']
        password = request.form['password']
        passwordconfirm = request.form['passwordconfirm']
        email = request.form['email']

        if not request.form.get('terms'):
            message = "You must accept the rental terms and safety requirements"
        elif password != passwordconfirm:
            message = "Error, passwords do not match"
        else:
            results = DATABASE.ViewQuery("SELECT * FROM users WHERE email = ?", (email,))
            if results:
                message = "Error, user already exists"
            else:

                #UPLOAD A FILE
                filepath = ''
                app.logger.info(request.files)
                if 'file' in request.files:
                    
                    file = request.files['file']
                    if file and allowed_file(file.filename):
                        filename = secure_filename(file.filename)
                        if not filename:
                            flash("Problem with file upload")
                            return render_template("register.html", message=message)
                        filename = f"{uuid.uuid4().hex}_{filename}"
                        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                        file.save(filepath)
                        flash("File uploaded successfully")
                    else:
                        flash("Problem with file upload")
                else:
                    flash("File not found")

                password = hash_password(password)
                DATABASE.ModifyQuery("INSERT INTO users (firstname, lastname, email, password, profilephoto) VALUES (?,?,?,?,?)", (firstname, lastname, email, password,filepath))
                message = "Success, users has been added"
                return redirect('./')

    return render_template("register.html", message=message)

#return a profile photo
@app.route('/profilephotos/<filename>')
def serve_file(filename):
    safe_filename = secure_filename(filename)
    if safe_filename != filename:
        abort(404)
    return send_from_directory(app.config['UPLOAD_FOLDER'], safe_filename)

#main method called web server application
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True) #runs a local server on port 5000
