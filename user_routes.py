from flask import Blueprint, request, jsonify, abort, current_app,session, redirect, render_template
from functools import wraps
from models import db, User, ParkingLot, ParkingSpot, Checkin, Checkout, Contact
import json
from datetime import datetime, timedelta
from sqlalchemy import extract, func
user_bp = Blueprint('user', __name__, url_prefix='/user')

def login_required():
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'user' not in session:
                return redirect('/login')
            return f(*args, **kwargs)
        return wrapper
    return decorator

@user_bp.route('/home', methods=['GET'])
@login_required()
def home():
    user_id = session['user']
    request_id = None
    lot_name = ""
    lot_address = ""
    vehicle_number = ""
    cost = 0
    name = User.query.filter_by(email=user_id).first().name
    entry_time = None
    p= User.query.filter_by(email=user_id).first_or_404().occupied
    results = (
        db.session.query(
            extract('year', Checkout.exit_timestamp).label('year'),
            extract('month', Checkout.exit_timestamp).label('month'),
            func.sum(Checkout.cost).label('total_cost')
        )
        .join(Checkin, Checkout.request_id == Checkin.request_id)
        .filter(Checkin.user_id == user_id)
        .group_by(
            extract('year', Checkout.exit_timestamp),
            extract('month', Checkout.exit_timestamp)
        )
        .order_by('year', 'month')
        .all()
    )

    if p:
        lot_id= ParkingSpot.query.filter_by(id=p).first().lot_id
        lot_name = ParkingLot.query.filter_by(id=lot_id).first().name
        lot_address = ParkingLot.query.filter_by(id=lot_id).first().location+ ", " + ParkingLot.query.filter_by(id=lot_id).first().pincode
        now= datetime.utcnow()
        entry_time = Checkin.query.filter_by(spot_id=p, user_id=user_id).order_by(Checkin.entry_timestamp.desc()).first().entry_timestamp
        cost= (now - entry_time).total_seconds() / 60 * ParkingLot.query.filter_by(id=lot_id).first().average_cost_per_minute
        vehicle_number = Checkin.query.filter_by(spot_id=p, user_id=user_id).order_by(Checkin.entry_timestamp.desc()).first().vehicle_number
        name= User.query.filter_by(email=user_id).first().name
        request_id = Checkin.query.filter_by(spot_id=p, user_id=user_id).order_by(Checkin.entry_timestamp.desc()).first().request_id

    # Convert to nested list
    nested_list = [[int(year), int(month), float(total_cost)] for year, month, total_cost in results]
    trend = []
    for a in nested_list:
        dic={1:'Jan', 2:'Feb', 3:'Mar', 4:'Apr', 5:'May', 6:'Jun',
              7:'Jul', 8:'Aug', 9:'Sep', 10:'Oct', 11:'Nov', 12:'Dec'}
        a[1] = dic[int(a[1])]
        trend.append([a[1]+"-"+str(a[0]), a[2]])
    trend_labels = [item[0] for item in trend]
    trend_data = [item[1] for item in trend]


    return render_template(
        "info/userdash.html",
        occupied=p,request_id=request_id, lot_name=lot_name, lot_address=lot_address,
        vehicle_number=vehicle_number, cost=cost, name=name,entry_time=entry_time,
        trend_labels=trend_labels,trend_data=trend_data
    )

@user_bp.route('/park', methods=['GET'])
@login_required()
def get_parking_lots():
    try:
        parking_lots = ParkingLot.query.all()
        result = []
        for lot in parking_lots:
            result.append({
                'id': lot.id,
                'pincode': lot.pincode,
                'name': lot.name,
                'location': lot.location,
                'average_cost_per_minute': lot.average_cost_per_minute,
                'current_capacity': ParkingSpot.query.filter_by(lot_id=lot.id, available=True).count()
            })
        return render_template("/search/userlots.html", lots=result)
    except Exception as e:
        return render_template("/pop/alert_redirect.html", message="Internal server error.", redirect_url="/user/home")


@user_bp.route('/checkin/<int:lot>', methods=['GET', 'POST'])
@login_required()
def checkin_spot(lot):
    user_id = session['user']
    user = User.query.filter_by(email=user_id).first_or_404()

    if request.method == 'GET':
        lot_data = ParkingLot.query.get_or_404(lot)
        return render_template('/pop/checkin.html', lot=lot_data)
    if user.occupied:
        return render_template('/pop/alert_redirect.html',
                               message='You already have an active reservation.',
                               redirect_url='/user/home',
                               delay=2)

    spot = ParkingSpot.query.filter_by(lot_id=lot, available=True).first()
    if not spot:
        return render_template('/pop/alert_redirect.html',
                               message='No available parking spots in this lot.',
                               redirect_url='/user/home',
                               delay=2)

    vehicle_number = request.form.get('vehicle_number')
    if not vehicle_number:
        return render_template('/pop/alert_redirect.html',
                               message='Vehicle number is required.',
                               redirect_url=f'/user/checkin/{lot}',
                               delay=2)

    spot.available = False
    new_reservation = Checkin(
        spot_id=spot.id,
        user_id=user_id,
        entry_timestamp=datetime.utcnow(),
        vehicle_number=vehicle_number
    )
    user.occupied = spot.id

    db.session.add(new_reservation)
    db.session.commit()

    return render_template('/pop/alert_redirect.html',
                           message='Spot reserved successfully!',
                           redirect_url='/user/home',
                           delay=2)



@user_bp.route('/checkout/<int:spot>', methods=['GET', 'POST'])
@login_required()
def checkout_spot(spot):
    user_id = session['user']
    spot_id = spot
    spot_data = ParkingSpot.query.get_or_404(spot_id)
    lot = ParkingLot.query.get_or_404(spot_data.lot_id)

    reservation = Checkin.query.filter_by(spot_id=spot_id, user_id=user_id).order_by(Checkin.entry_timestamp.desc()).first()

    if not reservation:
        return render_template("/pop/alert_redirect.html", message="Reservation not found.", redirect_url="/user/home")

    now = datetime.utcnow()
    cost = (now - reservation.entry_timestamp).total_seconds() / 60 * lot.average_cost_per_minute

    if request.method == 'GET':
        return render_template(
            "pop/checkout.html",
            lot=lot,
            spot=spot_data,
            reservation=reservation,
            cost=round(cost, 2),
            now=now
        )

    new_checkout = Checkout(
        request_id=reservation.request_id,
        exit_timestamp=now,
        cost=cost
    )

    db.session.add(new_checkout)
    User.query.filter_by(email=user_id).update({'occupied': 0})
    spot_data.available = True
    db.session.commit()

    return render_template("/pop/alert_redirect.html", message=f"Checkout successful. Total cost: ₹{round(cost, 2)}", redirect_url="/user/home")


@user_bp.route('/reservations', methods=['GET'])
@login_required()
def get_reservations():
    user_id = session['user']
    name = User.query.filter_by(email=user_id).first().name

    try:
        reservations = (
            db.session.query(Checkin, Checkout)
            .join(Checkout, Checkin.request_id == Checkout.request_id)
            .all()
        )
        reservation_list = []
        for checkin, checkout in reservations:
                if checkin.user_id == user_id:
                    reservation_list.append({
                        'parking_lot': ParkingLot.query.filter_by(id=ParkingSpot.query.filter_by(id=checkin.spot_id).first().lot_id).first().name, #ParkingLot.query.filter_by(id=checkin.spot.lot_id).first().name,
                        'spot_id': checkin.spot_id,
                        'entry_timestamp': checkin.entry_timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                        'exit_timestamp': checkout.exit_timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                        'vehicle_number': checkin.vehicle_number,
                        'cost': checkout.cost
                    })
        
        if not reservation_list:
            return render_template("pop/alert_redirect.html", message="No reservations yet.", redirect_url="/user/home", delay=2)        
        return render_template("search/userres.html", name=name, reservations=reservation_list, active_page='reservations')
    except Exception as e:
        print(e)
        return jsonify({'error': 'Internal server error'}), 500


@user_bp.route('/contact', methods=['GET', 'POST'])
@login_required()
def contact_support():
    user_id = session['user']
    
    if request.method == 'GET':
        return render_template('pop/contact.html', active_page='contact')
    
    # POST
    data = request.get_json()
    message = data.get('message')
    query_type = data.get('query_type')

    if not all([message, query_type]):
        return jsonify({'error': 'All fields are required'}), 400

    new_message = Contact(
        email=user_id,
        message=message,
        query_type=query_type,
        timestamp=datetime.utcnow()
    )
    db.session.add(new_message)
    db.session.commit()

    return jsonify({'msg': 'Message sent to support successfully'}), 200

