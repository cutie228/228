from flask_sqlalchemy import SQLAlchemy
from datetime import datetime


db = SQLAlchemy()


class Table(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    number = db.Column(db.String(10), nullable=False, unique=True)
    zone = db.Column(db.String(50), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    features = db.Column(db.String(255), default='')
    location_note = db.Column(db.String(120), default='')
    status = db.Column(db.String(30), default='свободен')
    min_order = db.Column(db.Float, default=0)

    reservations = db.relationship('Reservation', back_populates='table', lazy=True)


class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), default='')
    preferences = db.Column(db.String(255), default='')
    restrictions = db.Column(db.String(255), default='')
    loyalty_status = db.Column(db.String(50), default='Стандарт')
    visit_history = db.Column(db.Text, default='')

    reservations = db.relationship('Reservation', back_populates='client', lazy=True)


class Reservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_no = db.Column(db.String(20), nullable=False, unique=True)
    date = db.Column(db.String(20), nullable=False)
    time = db.Column(db.String(10), nullable=False)
    guests_count = db.Column(db.Integer, nullable=False)

    table_id = db.Column(db.Integer, db.ForeignKey('table.id'))
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'))

    initiator_name = db.Column(db.String(100), default='')
    initiator_phone = db.Column(db.String(20), default='')
    initiator_email = db.Column(db.String(100), default='')

    confirmation_status = db.Column(db.String(30), default='Подтверждено')
    booking_status = db.Column(db.String(30), default='Забронирован')
    special_requests = db.Column(db.String(255), default='')

    prepayment = db.Column(db.Boolean, default=False)
    attendance_mark = db.Column(db.String(30), default='Ожидается')
    cancellation_reason = db.Column(db.String(255), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    table = db.relationship('Table', back_populates='reservations')
    client = db.relationship('Client', back_populates='reservations')


class Waitlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), default='')
    guests_count = db.Column(db.Integer, nullable=False)
    desired_date = db.Column(db.String(20), default='')
    desired_time = db.Column(db.String(20), nullable=False)
    notes = db.Column(db.String(255), default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
