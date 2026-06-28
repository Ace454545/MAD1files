

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from sqlalchemy.orm import relationship

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'User'
    email = db.Column(db.String(100), primary_key=True)  
    password = db.Column(db.String(128), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    occupied = db.Column(db.Integer, default=0)  

class ParkingLot(db.Model):
    __tablename__ = 'ParkingLot'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    pincode = db.Column(db.String(10), nullable=False)
    average_cost_per_minute = db.Column(db.Float, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    spots = relationship("ParkingSpot", back_populates="lot")

class ParkingSpot(db.Model):
    __tablename__ = 'ParkingSpot'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    lot_id = db.Column(db.Integer, db.ForeignKey('ParkingLot.id'), nullable=False)
    available = db.Column(db.Boolean, default=True)

    lot = relationship("ParkingLot", back_populates="spots")

class Checkin(db.Model):
    __tablename__ = 'Checkin'
    request_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    spot_id = db.Column(db.Integer, db.ForeignKey('ParkingSpot.id'), nullable=False)
    user_id = db.Column(db.String(100), db.ForeignKey('User.email'), nullable=False)
    entry_timestamp = db.Column(db.DateTime, nullable=False)
    vehicle_number = db.Column(db.String(20), nullable=False)

class Checkout(db.Model):
    __tablename__ = 'Checkout'
    request_id = db.Column(db.Integer, db.ForeignKey('Checkin.request_id'), primary_key=True)
    exit_timestamp = db.Column(db.DateTime, nullable=False)
    cost = db.Column(db.Float, nullable=False)

class Contact(db.Model):
    __tablename__ = 'Contact'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    query_type = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)



