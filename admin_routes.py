from flask import Blueprint, request, jsonify, render_template,session, redirect
from functools import wraps
from models import db, User, ParkingLot, ParkingSpot, Contact, Checkin, Checkout
import json
from datetime import datetime
from sqlalchemy import func, desc
from sqlalchemy.orm import aliased
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required():
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'user' not in session or session.get('user') != 'admin@spark.com':
                return redirect('/login')
            return f(*args, **kwargs)
        return wrapper
    return decorator


@admin_bp.route('/users', methods=['GET'])
@admin_required()
def get_users():
    users = User.query.all()
    user_list = [{'email': user.email, 'name': user.name, 'occupied': user.occupied} for user in users]
    return render_template("search/users.html", users=user_list, active_page='users')

@admin_bp.route('/home', methods=['GET'])
@admin_required()
def admin_home():
    querycount= Contact.query.count()
    query = (
        db.session.query(
            func.extract('year', Checkout.exit_timestamp).label('year'),
            func.extract('month', Checkout.exit_timestamp).label('month'),
            func.count().label('count')
        )
        .group_by(
            func.extract('year', Checkout.exit_timestamp),
            func.extract('month', Checkout.exit_timestamp)
        )
        .order_by('year', 'month')
    )



    results = query.all()

    trend = []
    month_map = {1:'Jan', 2:'Feb', 3:'Mar', 4:'Apr', 5:'May', 6:'Jun',
                7:'Jul', 8:'Aug', 9:'Sep', 10:'Oct', 11:'Nov', 12:'Dec'}

    for row in results:
        month_name = month_map[int(row.month)]
        trend.append([f"{month_name}-{int(row.year)}", row.count])

    query = (
        db.session.query(
            ParkingLot.name,
            func.count().label('occurrences')
        )
        .select_from(Checkin)
        .join(Checkout, Checkin.request_id == Checkout.request_id)
        .join(ParkingSpot, Checkin.spot_id == ParkingSpot.id)
        .join(ParkingLot, ParkingSpot.lot_id == ParkingLot.id)
        .group_by(ParkingLot.name)
        .order_by(desc('occurrences'))
        .limit(5)
    )
    poplots = [ [name, count] for name, count in query.all() ]
    poplot_labels = [lot[0] for lot in poplots]
    poplot_data = [lot[1] for lot in poplots]
    trend_labels = [item[0] for item in trend]
    trend_data = [item[1] for item in trend]

    return render_template('info/admindash.html',
        querycount=querycount,
        poplot_labels=poplot_labels,
        poplot_data=poplot_data,
        trend_labels=trend_labels,
        trend_data=trend_data
    )

@admin_bp.route('/reservations', methods=['GET'])
@admin_required()
def get_reservations():
    reservations = (
        db.session.query(Checkin, Checkout)
        .join(Checkout, Checkin.request_id == Checkout.request_id)
        .all()
    )

    reservation_list = []
    for checkin, checkout in reservations:
        reservation_list.append({
            'request_id': checkin.request_id,
            'spot_id': checkin.spot_id,
            'user_id': checkin.user_id,
            'entry_timestamp': checkin.entry_timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'exit_timestamp': checkout.exit_timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'vehicle_number': checkin.vehicle_number,
            'cost': checkout.cost
        })

    return render_template("search/reservations.html", reservations=reservation_list)



@admin_bp.route('/parking_lots', methods=['GET'])
@admin_required()
def get_parking_lots():
    parking_lots = ParkingLot.query.all()
    lot_list = []
    for lot in parking_lots:
        lot_list.append({
            'id': lot.id,
            'name': lot.name,
            'location': lot.location,
            'pincode': lot.pincode,
            'average_cost_per_minute': lot.average_cost_per_minute,
            'capacity': lot.capacity,
            'current_capacity': ParkingSpot.query.filter_by(lot_id=lot.id, available=True).count(),
            'spots': [[spot.id, spot.available] for spot in ParkingSpot.query.filter_by(lot_id=lot.id).all()]
        })
    return render_template("search/adminlots.html", lots=lot_list, active_page='parking_lots')



@admin_bp.route('/contact_queries', methods=['GET'])
@admin_required()
def get_contact_queries():
    contact_queries = Contact.query.order_by(Contact.timestamp.desc()).all()
    query_list = []
    for query in contact_queries:
        query_list.append({
            'id': query.id,
            'query_type': query.query_type,
            'message': query.message,
            'user_email': query.email,  # assuming user_id stores email (from your previous data model)
            'timestamp': query.timestamp.strftime('%d-%m-%y %H:%M')
        })
    return render_template('search/queries.html', queries=query_list)


@admin_bp.route('/create_parking_lot', methods=['GET', 'POST'])
@admin_required()
def create_parking_lot():
    if request.method == 'GET':
        return render_template('pop/addlot.html', active_page='parking_lots')
    data = request.get_json()
    name = data.get('name')
    location = data.get('location')
    pincode = data.get('pincode')
    average_cost_per_minute = data.get('average_cost_per_minute')
    capacity = data.get('capacity', 0)

    if not all([name, location, pincode, average_cost_per_minute, capacity]):
        return jsonify({'error': 'Missing required fields'}), 400

    new_lot = ParkingLot(
        name=name,
        location=location,
        pincode=pincode,
        average_cost_per_minute=average_cost_per_minute,
        capacity=capacity
    )
    db.session.add(new_lot)
    db.session.commit()  

    for _ in range(capacity):
        new_spot = ParkingSpot(lot_id=new_lot.id)
        db.session.add(new_spot)
    db.session.commit()

    return jsonify({'msg': 'Parking lot created successfully'}), 201



@admin_bp.route('/delete_parking_lot/<int:lot_id>', methods=['GET', 'DELETE'])
@admin_required()
def delete_parking_lot(lot_id):
    lot = ParkingLot.query.get(lot_id)
    if not lot:
        if request.method == 'GET':
            return render_template("pop/alert_redirect.html", message="Parking lot not found", redirect_url="/admin/parking_lots")
        return jsonify({'error': 'Parking lot not found'}), 404

    occupied_spots = ParkingSpot.query.filter_by(lot_id=lot_id, available=False).count()
    if occupied_spots > 0:
        if request.method == 'GET':
            return render_template("pop/alert_redirect.html", message="Cannot delete parking lot with occupied spots.", redirect_url="/admin/parking_lots")
        return jsonify({'error': 'Cannot delete parking lot with occupied spots'}), 400

    ParkingSpot.query.filter_by(lot_id=lot_id).delete()
    db.session.delete(lot)
    db.session.commit()

    if request.method == 'GET':
        return render_template("pop/alert_redirect.html", message="Parking lot deleted successfully!", redirect_url="/admin/parking_lots")
    return jsonify({'msg': 'Parking lot deleted successfully'}), 200


@admin_bp.route('/spot/<int:spot_id>', methods=['GET'])
@admin_required()
def get_parking_spot(spot_id):
    spot = ParkingSpot.query.get(spot_id)
    if not spot:
        return render_template(
            'alert_redirect.html',
            message='Parking spot not found.',
            redirect_url='/admin/parking_lots'
        )
    
    lot = ParkingLot.query.get(spot.lot_id)
    reservation = Checkin.query.filter_by(spot_id=spot_id).order_by(Checkin.entry_timestamp.desc()).first()

    context = {
        'id': spot.id,
        'lot_id': spot.lot_id,
        'available': spot.available,
        'lot_name': lot.name
    }

    if not spot.available and reservation:
        context.update({
            'request_id': reservation.request_id,
            'user_id': reservation.user_id,
            'entry_timestamp': reservation.entry_timestamp.strftime('%Y-%m-%d %H:%M'),
            'vehicle_number': reservation.vehicle_number
        })

    return render_template('info/spot.html', **context, active_page='parking_lots')



@admin_bp.route('/vacate/<int:spot_id>', methods=['GET', 'POST'])
@admin_required()
def vacate_parking_spot(spot_id):
    spot = ParkingSpot.query.get(spot_id)
    if not spot:
        return render_template(
            "/pop/alert_redirect.html",
            message="Parking spot not found.",
            redirect_url="/admin/parking_lots"
        )

    if spot.available:
        return render_template(
            "/pop/alert_redirect.html",
            message="Parking spot is already vacant.",
            redirect_url=f"/admin/spot/{spot_id}"
        )

    checkin = Checkin.query.filter_by(spot_id=spot_id).order_by(Checkin.entry_timestamp.desc()).first()
    if checkin:
        db.session.delete(checkin)
    user= User.query.filter_by(email=checkin.user_id).first()
    user.occupied = 0
    spot.available = True
    db.session.commit()

    return render_template(
        "/pop/alert_redirect.html",
        message="Parking spot vacated successfully.",
        redirect_url=f"/admin/spot/{spot_id}"
    )


@admin_bp.route('/resolve_contact_query/<int:query_id>', methods=['GET', 'DELETE'])
@admin_required()
def resolve_contact_query(query_id):
    query = Contact.query.get(query_id)
    if not query:

        if request.method == 'GET':
            return render_template(
                '/pop/alert_redirect.html',
                message='Contact query not found.',
                redirect_url='/admin/contact_queries'
            )

        return jsonify({'error': 'Contact query not found'}), 404

    db.session.delete(query)
    db.session.commit()

    if request.method == 'GET':
        return render_template(
            '/pop/alert_redirect.html',
            message='Contact query resolved successfully.',
            redirect_url='/admin/contact_queries'
        )
    return jsonify({'msg': 'Contact query resolved successfully'}), 200


@admin_bp.route('/update_parking_lot/<int:lot_id>', methods=['GET', 'POST'])
@admin_required()
def update_parking_lot(lot_id):
    lot = ParkingLot.query.get(lot_id)
    if not lot:
        return jsonify({'error': 'Parking lot not found'}), 404

    if request.method == 'GET':
        return render_template('pop/editlot.html', lot=lot, active_page='parking_lots')

    data = request.get_json()
    name = data.get('name')
    location = data.get('location')
    pincode = data.get('pincode')
    average_cost_per_minute = data.get('average_cost_per_minute')
    capacity = data.get('capacity')

    if not all([name, location, pincode, average_cost_per_minute, capacity]):
        return jsonify({'error': 'Missing required fields'}), 400

    occupied_spots = ParkingSpot.query.filter_by(lot_id=lot_id, available=False).count()
    if capacity < occupied_spots:
        return jsonify({'error': 'New capacity cannot be less than current occupied spots'}), 400

    current_capacity = lot.capacity

    if capacity < current_capacity:
        excess = current_capacity - capacity
        available_spots = ParkingSpot.query.filter_by(lot_id=lot_id, available=True).limit(excess).all()
        if len(available_spots) < excess:
            return jsonify({'error': 'Not enough available spots to safely reduce capacity'}), 400
        for spot in available_spots:
            db.session.delete(spot)

    if capacity > current_capacity:
        for _ in range(capacity - current_capacity):
            db.session.add(ParkingSpot(lot_id=lot_id))

    lot.name = name
    lot.location = location
    lot.pincode = pincode
    lot.average_cost_per_minute = average_cost_per_minute
    lot.capacity = capacity
    db.session.commit()

    return jsonify({'msg': 'Parking lot updated successfully'}), 200
