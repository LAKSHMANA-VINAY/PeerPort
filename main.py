from flask import Flask, render_template, request, redirect, flash,session, url_for
import mysql.connector
from datetime import datetime
import re
import requests
from decimal import Decimal
import json
import uuid

app = Flask(__name__)

app.secret_key = '@A*Laxman!@$#12!^&77HG'

config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'PeerPort'
}

connection = mysql.connector.connect(**config)

def validate_password(pw):
    if len(pw) < 10 or len(pw) > 20:
        return False
    if not re.search(r"[A-Za-z]", pw):
        return False
    if not re.search(r"\d", pw):
        return False
    return True

@app.route('/admin')
def admin():
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()
    cursor.close()
    return render_template('admin.html', users=users)

@app.route('/update_verification', methods=['POST'])
def update_verification():
    user_id = request.form['user_id']
    action = request.form['action']

    verified_value = 1 if action == 'approve' else 0

    cursor = connection.cursor()
    cursor.execute("UPDATE users SET user_verified = %s WHERE user_id = %s", (verified_value, user_id))
    connection.commit()
    cursor.close()

    return redirect(url_for('admin'))

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/login', methods = ['GET','POST'])
def login():
    if request.method == 'GET':
        msg = request.args.get('msg')
        return render_template('index.html', msg=msg)
    else:
        user_email = request.form['user_email']
        user_password = request.form['user_password']

        try:
            cursor = connection.cursor()
            cursor.execute("SELECT * FROM users WHERE user_email = %s and user_password = %s", (user_email, user_password))
            user = cursor.fetchone()
            if user:
                session['user_email'] = user_email
                session['id'] = user[0]
                session['user_id'] = user[1]
                if user[8]:
                    return redirect('/welcome')
                else:
                    return redirect(url_for('login', msg="Verification required. Please check back soon to continue."))
                
            else:
                return redirect(url_for('login', msg="Incorrect email or password. Please try again."))
            
        except Exception as e:
            print(e)
            return redirect(url_for('login', msg="Unexpected error occurred. Please retry."))
        
        finally:
            cursor.close()

@app.route('/register', methods = ['GET','POST'])
def register():
    if request.method == 'POST':
        user_name = request.form['user_name']
        user_email = request.form['user_email']
        user_password = request.form['user_password']
        user_gender = request.form['user_gender']
        user_phone = request.form['user_phone']
        user_address = request.form['user_address']
        
        if not validate_password(user_password):
            return redirect(url_for('login', msg="Failed: Password must be 10-20 characters long and contain both letters and numbers."))
        
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT * FROM users WHERE user_email = %s", (user_email,))
            user = cursor.fetchone()

            if user:
                return render_template('index.html',msg="User already exists")

            else:
                cursor.execute("INSERT INTO users (user_name, user_email, user_password, user_gender, user_phone, user_address) VALUES (%s, %s, %s, %s, %s, %s)", 
                            (user_name, user_email, user_password, user_gender, user_phone, user_address))
                connection.commit()

                user_db_id = cursor.lastrowid
                user_id = f"USER{user_db_id:08d}"

                update_query = "UPDATE users SET user_id = %s WHERE id = %s"
                cursor.execute(update_query, (user_id, user_db_id))
                connection.commit()

            return redirect(url_for('login', msg="Your PeerPort account is ready. Time to log in!"))

        except Exception as e:
            return render_template('index.html',msg="Unexpected error occurred. Please retry.")

        finally:
            cursor.close()

    return redirect(url_for('login')) 

@app.route('/welcome')
def welcome():
    if 'user_id' in session:
        if request.method == 'GET':
            msg = request.args.get('msg')
        return render_template('welcome.html', msg=msg)
    else:
        return redirect(url_for('login', msg="Please log in to access the dashboard."))

@app.route('/submit_pnr', methods=['POST'])
def submit_pnr():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    pnr = request.form.get("pnr").strip()
    cursor = connection.cursor(dictionary=True)

    try:
        # Check if PNR already exists
        cursor.execute("SELECT * FROM travels WHERE user_pnr = %s", (pnr,))
        if cursor.fetchone():
            return redirect(url_for('welcome', msg="PNR already exists."))
        
        # Call the API
        url = f"https://irctc-indian-railway-pnr-status.p.rapidapi.com/getPNRStatus/{pnr}"
        headers = {
            "x-rapidapi-key": "4f46823c82mshc414203004bd536p14d485jsnc3bea3133452",
            "x-rapidapi-host": "irctc-indian-railway-pnr-status.p.rapidapi.com"
        }
        response = requests.get(url, headers=headers)
        data = response.json()
        if not data.get("success") or "data" not in data:
            return redirect(url_for('welcome', msg="Invalid PNR or data not found."))
        
        p = data["data"]
        passenger = p["passengerList"][0]

        status = passenger.get("currentStatus", "").upper()
        if status not in ["RAC", "CNF"]:
            return redirect(url_for('welcome', msg="Only RAC or Confirmed tickets are accepted."))

        date_journey = datetime.strptime(p.get("dateOfJourney", ""), "%b %d, %Y %I:%M:%S %p")
        date_journey_formatted = date_journey.strftime("%Y-%m-%d %H:%M:%S") 

        arrival_datetime = datetime.strptime(p.get("arrivalDate", ""), "%b %d, %Y %I:%M:%S %p")
        arrival_datetime_formatted = arrival_datetime.strftime("%Y-%m-%d %H:%M:%S") 

        insert_query = """
            INSERT INTO travels (
                user_id, user_pnr, user_from, user_to,
                user_train_no, user_date_travel, user_date_arrival, user_train_name,
                boarding_point, reservation_upto, current_status,
                seat_no, coach, ticket_fare
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(insert_query, (
            session['id'],
            p.get("pnrNumber", ""),
            p.get("sourceStation", ""),
            p.get("destinationStation", ""),
            p.get("trainNumber", ""),
            date_journey_formatted,
            arrival_datetime_formatted,
            p.get("trainName", ""),
            p.get("boardingPoint", ""),
            p.get("reservationUpto", ""),
            status,
            passenger.get("currentBerthNo", ""),
            passenger.get("currentCoachId", ""),
            p.get("ticketFare", 0)
        ))

        last_id = cursor.lastrowid
        travel_id = f"TRAVEL{last_id:08d}"
        cursor.execute("UPDATE travels SET travel_id = %s WHERE id = %s", (travel_id, last_id))
        connection.commit()

        return redirect(url_for('welcome', msg="PNR submitted successfully."))

    except Exception as e:
        print("PNR Submission Error:", e)
        return redirect(url_for('welcome', msg="Error occurred. Try again."))
    finally:
        cursor.close()


@app.route('/find_traveller', methods=['GET', 'POST'])
def find_traveller():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    searched = False
    travellers = []
    selected_source = None
    selected_destination = None
    with open('README\stations.json', 'r') as f:
        stations = json.load(f)
        stations.sort(key=lambda s: s['STATION NAME'])

    if request.method == 'POST':
        searched = True
        source = request.form.get('source')
        destination = request.form.get('destination')

        selected_destination = destination
        selected_source =  source

        cursor = connection.cursor(dictionary=True)

        try:
            # Fetch matched travels
            cursor.execute("""
                SELECT 
                    t.id,
                    t.user_id, 
                    u.user_name,
                    ROUND(t.ticket_fare * 0.08, 2)+20 AS delivery_cost,
                    (
                        SELECT COUNT(*) 
                        FROM delivery d 
                        WHERE d.travel_id = t.id
                    ) AS delivery_count,
                    (
                        SELECT ROUND(AVG(d.rating), 1)
                        FROM delivery d
                        WHERE d.travel_id = t.id AND d.rating IS NOT NULL
                    ) AS avg_rating
                FROM travels t
                JOIN users u ON t.user_id = u.id
                WHERE t.user_from = %s AND t.user_to = %s
            """, (source, destination))
            travellers = cursor.fetchall()

        except Exception as e:
            print("Error fetching travellers:", e)

        finally:
            cursor.close()

    return render_template('find_traveller.html', stations=stations, travellers=travellers, selected_source=selected_source, selected_destination=selected_destination, searched=searched)

@app.route('/send_request', methods=['GET', 'POST'])
def send_request():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = connection.cursor(dictionary=True)

    if request.method == 'GET':
        travel_id = request.args.get('travel_id')
        if not travel_id:
            return redirect(url_for('find_traveller'))

        cursor.execute("""
            SELECT t.id, t.travel_id, t.ticket_fare,
                   u.id AS traveller_id, u.user_name, u.user_phone
            FROM travels t
            JOIN users u ON t.user_id = u.id
            WHERE t.id = %s
        """, (travel_id,))
        travel = cursor.fetchone()
        cursor.close()

        if not travel:
            flash("Traveller not found.")
            return redirect(url_for('find_traveller'))

        fare = Decimal(travel['ticket_fare'])
        total_cost = round(fare * Decimal('0.08') + Decimal('20.00'), 2)

        return render_template('send_request.html', travel=travel, total_cost=total_cost)

    else:
        # POST: process form submission
        travel_id = request.form['travel_id']
        client_email = request.form['client_email'].strip().lower()
        item_name = request.form['item_name'].strip()
        item_image = request.form['item_image'].strip() or None

        # Get numeric sender user id from session's user_id string
        cursor.execute("SELECT id FROM users WHERE user_id = %s", (session['user_id'],))
        sender = cursor.fetchone()
        if not sender:
            cursor.close()
            flash("Session expired or invalid. Please login again.")
            return redirect(url_for('login'))
        sender_id = sender['id']

        # Get travel info by travel_id string
        cursor.execute("SELECT id, ticket_fare, user_id FROM travels WHERE travel_id = %s", (travel_id,))
        travel = cursor.fetchone()
        if not travel:
            cursor.close()
            flash("Invalid travel selection.")
            return redirect(url_for('find_traveller'))

        fare = Decimal(travel['ticket_fare'])
        total_cost = round(fare * Decimal('0.08') + Decimal('20.00'), 2)
        platform_cost = Decimal('20.00')
        delivery_cost = round(total_cost - platform_cost, 2)

        # Lookup client by email
        cursor.execute("SELECT id FROM users WHERE user_email = %s", (client_email,))
        client = cursor.fetchone()
        if not client:
            cursor.close()
            flash("Client email not found.")
            return redirect(request.url)

        # Insert delivery row (without delivery_id)
        cursor.execute("""
            INSERT INTO delivery (
                travel_id, user_sender_id,
                user_receiver_id, user_client_id,
                item_name, item_image,
                delivery_cost, platform_cost, total_cost,
                status
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            travel['id'],
            sender_id,
            travel['user_id'],
            client['id'],
            item_name,
            item_image,
            delivery_cost,
            platform_cost,
            total_cost,
            'PENDING'
        ))
        connection.commit()

        delivery_row_id = cursor.lastrowid
        delivery_id = f"DELIVERY{delivery_row_id:08d}"

        # Update delivery_id column
        cursor.execute("UPDATE delivery SET delivery_id = %s WHERE id = %s", (delivery_id, delivery_row_id))
        connection.commit()
        cursor.close()

        return redirect(url_for('find_traveller', msg="✅ Request sent successfully! You can view it in your Order History."))

@app.route('/find_customer', methods=['GET', 'POST'])
def find_customer():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = connection.cursor(dictionary=True)

    # Fetch user.id from session
    cursor.execute("SELECT id FROM users WHERE user_id = %s", (session['user_id'],))
    user = cursor.fetchone()
    if not user:
        cursor.close()
        return redirect(url_for('logout'))

    user_internal_id = user['id']

    if request.method == 'POST':
        # Accept delivery
        delivery_id = request.form.get('delivery_id')
        cursor.execute("UPDATE delivery SET status = 'ACCEPTED' WHERE delivery_id = %s AND user_receiver_id = %s", (delivery_id, user_internal_id))
        connection.commit()

    # Fetch delivery requests assigned to this user and not yet accepted
    cursor.execute("""
        SELECT 
            d.delivery_id,
            d.item_name,
            d.item_image,
            d.delivery_cost,
            d.status,
            t.user_from,
            t.user_to,
            t.user_date_travel,
            us.user_name AS sender_name,
            us.user_phone AS sender_phone,
            uc.user_name AS receiver_name,
            uc.user_phone AS receiver_phone
        FROM delivery d
        JOIN travels t ON d.travel_id = t.id
        LEFT JOIN users us ON d.user_sender_id = us.id
        LEFT JOIN users uc ON d.user_client_id = uc.id
        WHERE d.user_receiver_id = %s AND d.status = 'PENDING'
    """, (user_internal_id,))
    
    requests = cursor.fetchall()
    cursor.close()

    return render_template('find_customer.html', requests=requests)

@app.route('/my_deliveries')
def my_deliveries():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = connection.cursor(dictionary=True)

    # Get internal user ID
    cursor.execute("SELECT id FROM users WHERE user_id = %s", (session['user_id'],))
    user = cursor.fetchone()
    if not user:
        cursor.close()
        return redirect(url_for('logout'))
    user_id = user['id']

    # Fetch deliveries where the current user is the traveller and status is accepted or further
    cursor.execute("""
        SELECT 
            d.delivery_id,
            d.item_name,
            d.item_image,
            d.status,
            d.rating,
            t.user_date_travel,
            t.user_from,
            t.user_to,
            us.user_name AS sender_name,
            us.user_phone AS sender_phone,
            ur.user_name AS receiver_name,
            ur.user_phone AS receiver_phone
        FROM delivery d
        JOIN travels t ON d.travel_id = t.id
        LEFT JOIN users us ON d.user_sender_id = us.id
        LEFT JOIN users ur ON d.user_client_id = ur.id
        WHERE t.user_id = %s
        AND d.status IN ('ACCEPTED', 'IN_TRANSIT', 'DELIVERED')
        ORDER BY t.user_date_travel DESC
    """, (user_id,))
    deliveries = cursor.fetchall()
    cursor.close()

    return render_template('my_deliveries.html', deliveries=deliveries)

@app.route('/update_delivery_status', methods=['POST'])
def update_delivery_status():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    delivery_id = request.form.get('delivery_id')
    new_status = request.form.get('new_status')

    cursor = connection.cursor()
    cursor.execute("UPDATE delivery SET status = %s WHERE delivery_id = %s", (new_status, delivery_id))
    connection.commit()
    cursor.close()

    return redirect(url_for('my_deliveries'))

@app.route('/order_history')
def order_history():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = connection.cursor(dictionary=True)

    try:
        user_internal_id = session['id']

        cursor.execute("""
        SELECT 
            d.item_name,
            d.item_image,
            d.total_cost,
            d.status,
            s.user_name AS sender_name,
            s.user_phone AS sender_phone,
            t.user_name AS traveller_name,
            t.user_phone AS traveller_phone,
            r.user_name AS receiver_name,
            r.user_phone AS receiver_phone,
            tr.user_train_no AS train_no
        FROM delivery d
        JOIN users s ON d.user_sender_id = s.id
        JOIN users r ON d.user_client_id = r.id
        JOIN travels tr ON d.travel_id = tr.id
        JOIN users t ON tr.user_id = t.id
        WHERE d.user_sender_id = %s OR d.user_client_id = %s
        """, (user_internal_id, user_internal_id))

        deliveries = cursor.fetchall()

    except Exception as e:
        print("Order history error:", e)
        deliveries = []

    finally:
        cursor.close()

    return render_template('order_history.html', deliveries=deliveries)

@app.route('/payments')
def payments():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['id']
    cursor = connection.cursor(dictionary=True)

    try:
        # For traveller (user is delivery recipient)
        cursor.execute("""
            SELECT 
                d.delivery_id, d.delivery_cost, d.payment_status, d.status
            FROM delivery d
            WHERE d.user_receiver_id = %s 
            AND d.status IN ('ACCEPTED', 'IN_TRANSIT', 'DELIVERED')
        """, (user_id,))
        traveller_deliveries = cursor.fetchall()

        # For sender or receiver (who pay)
        cursor.execute("""
            SELECT 
                d.delivery_id, d.total_cost, d.payment_status
            FROM delivery d
            WHERE (d.user_sender_id = %s OR d.user_client_id = %s)
            AND d.status IN ('ACCEPTED', 'IN_TRANSIT', 'DELIVERED')
        """, (user_id, user_id))
        user_payments = cursor.fetchall()

        return render_template('payments.html',
                               traveller_deliveries=traveller_deliveries,
                               user_payments=user_payments)

    except Exception as e:
        print("Payment Fetch Error:", e)
        return render_template('payments.html', error="Something went wrong!")

    finally:
        cursor.close()

@app.route('/pay_now/<delivery_id>', methods=['POST'])
def pay_now(delivery_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cursor = connection.cursor()

    txnid = uuid.uuid4().hex[:20]

    try:
        cursor.execute("""
            UPDATE delivery
            SET payment_status = 'COMPLETED',
                transaction_id = %s
            WHERE delivery_id = %s
        """, (txnid, delivery_id))
        connection.commit()
    except Exception as e:
        connection.rollback()
    finally:
        cursor.close()

    return redirect(url_for('payments'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login', msg="You have been logged out successfully."))

if __name__ == '__main__':
    app.run(debug=True)