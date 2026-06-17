import csv
import io
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, make_response
from config import Config
from models import db, Table, Client, Reservation, Waitlist

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)


@app.before_request
def create_tables():
    db.create_all()


def generate_request_no():
    count = Reservation.query.count() + 1
    return f'BRN-{datetime.now().strftime("%Y%m%d")}-{count:03d}'


def parse_feature_text(table):
    return ' '.join(filter(None, [table.features or '', table.location_note or '', table.zone or ''])).lower()


def find_best_table(guests_count, preference_text, date, time):
    busy_ids = {
        r.table_id for r in Reservation.query.filter_by(date=date, time=time).filter(
            Reservation.booking_status.in_(['Забронирован', 'Занят'])
        ).all()
    }
    preference_text = (preference_text or '').lower()

    candidates = [t for t in Table.query.all() if t.id not in busy_ids and t.capacity >= guests_count]
    if not candidates:
        return None

    def score(table):
        extra = table.capacity - guests_count
        pref_bonus = 0
        features = parse_feature_text(table)
        if preference_text:
            for token in [x.strip() for x in preference_text.replace(',', ' ').split() if x.strip()]:
                if token in features:
                    pref_bonus += 3
        if table.status == 'свободен':
            pref_bonus += 1
        return (pref_bonus, -extra, -table.capacity)

    return sorted(candidates, key=score, reverse=True)[0]


def stats_payload(reservations):
    total = len(reservations)
    arrivals = sum(1 for r in reservations if r.attendance_mark == 'Прибыл')
    no_shows = sum(1 for r in reservations if r.attendance_mark == 'Неявка')
    prepaid = sum(1 for r in reservations if r.prepayment)
    return {
        'total': total,
        'arrivals': arrivals,
        'no_shows': no_shows,
        'prepaid': prepaid,
    }


def weekday_hour_stats():
    rows = Reservation.query.all()
    weekday = {}
    hourly = {}
    for r in rows:
        try:
            dt = datetime.strptime(f'{r.date} {r.time}', '%Y-%m-%d %H:%M')
            weekday_name = dt.strftime('%A')
            hour_label = dt.strftime('%H:00')
        except ValueError:
            weekday_name = 'Не указано'
            hour_label = r.time
        weekday[weekday_name] = weekday.get(weekday_name, 0) + 1
        hourly[hour_label] = hourly.get(hour_label, 0) + 1
    return weekday, hourly


@app.route('/')
def reservations():
    query = Reservation.query.join(Client).join(Table)

    date = request.args.get('date', '').strip()
    zone = request.args.get('zone', '').strip()
    status = request.args.get('status', '').strip()
    search = request.args.get('search', '').strip()
    sort = request.args.get('sort', 'date_desc').strip()

    if date:
        query = query.filter(Reservation.date == date)
    if zone:
        query = query.filter(Table.zone == zone)
    if status:
        query = query.filter(Reservation.booking_status == status)
    if search:
        search_like = f'%{search}%'
        query = query.filter(
            db.or_(
                Client.full_name.ilike(search_like),
                Client.phone.ilike(search_like),
                Reservation.request_no.ilike(search_like),
                Reservation.special_requests.ilike(search_like),
            )
        )

    sort_map = {
        'date_desc': [Reservation.date.desc(), Reservation.time.desc()],
        'date_asc': [Reservation.date.asc(), Reservation.time.asc()],
        'guests_desc': [Reservation.guests_count.desc()],
        'guests_asc': [Reservation.guests_count.asc()],
        'client_asc': [Client.full_name.asc()],
    }
    query = query.order_by(*sort_map.get(sort, sort_map['date_desc']))

    data = query.all()
    tables = Table.query.order_by(Table.number.asc()).all()
    clients = Client.query.order_by(Client.full_name.asc()).all()
    stats = stats_payload(data)
    weekday_stats, hourly_stats = weekday_hour_stats()

    return render_template(
        'reservations.html',
        reservations=data,
        tables=tables,
        clients=clients,
        stats=stats,
        weekday_stats=weekday_stats,
        hourly_stats=hourly_stats,
        filters={'date': date, 'zone': zone, 'status': status, 'search': search, 'sort': sort},
        zones=sorted({t.zone for t in tables}),
    )


@app.route('/tables')
def tables():
    q = request.args.get('q', '').strip()
    sort = request.args.get('sort', 'number').strip()
    query = Table.query
    if q:
        like = f'%{q}%'
        query = query.filter(
            db.or_(
                Table.number.ilike(like),
                Table.zone.ilike(like),
                Table.features.ilike(like),
                Table.location_note.ilike(like),
            )
        )
    if sort == 'capacity_desc':
        query = query.order_by(Table.capacity.desc())
    elif sort == 'zone':
        query = query.order_by(Table.zone.asc(), Table.number.asc())
    else:
        query = query.order_by(Table.number.asc())
    data = query.all()
    return render_template('tables.html', tables=data, q=q, sort=sort)


@app.route('/clients')
def clients():
    q = request.args.get('q', '').strip()
    sort = request.args.get('sort', 'name').strip()
    query = Client.query
    if q:
        like = f'%{q}%'
        query = query.filter(
            db.or_(
                Client.full_name.ilike(like),
                Client.phone.ilike(like),
                Client.email.ilike(like),
                Client.preferences.ilike(like),
                Client.restrictions.ilike(like),
            )
        )
    if sort == 'loyalty':
        query = query.order_by(Client.loyalty_status.asc(), Client.full_name.asc())
    else:
        query = query.order_by(Client.full_name.asc())
    data = query.all()
    return render_template('clients.html', clients=data, q=q, sort=sort)


@app.route('/add_reservation', methods=['POST'])
def add_reservation():
    date = request.form['date']
    time = request.form['time']
    guests_count = int(request.form['guests'])
    preference_text = request.form.get('special_requests', '')

    client_id_raw = request.form.get('client_id', '').strip()
    new_client_name = request.form.get('new_client_name', '').strip()
    new_client_phone = request.form.get('new_client_phone', '').strip()
    new_client_email = request.form.get('new_client_email', '').strip()

    if client_id_raw:
        client = Client.query.get(int(client_id_raw))
        if not client:
            flash('Выбранный клиент не найден.', 'danger')
            return redirect(url_for('reservations'))
    else:
        if not new_client_name or not new_client_phone:
            flash('Для нового клиента укажите имя и телефон.', 'danger')
            return redirect(url_for('reservations'))
        client = Client(
            full_name=new_client_name,
            phone=new_client_phone,
            email=new_client_email,
            preferences=request.form.get('new_client_preferences', '').strip(),
            restrictions=request.form.get('new_client_restrictions', '').strip(),
            loyalty_status=request.form.get('new_client_loyalty_status', 'Стандарт'),
        )
        db.session.add(client)
        db.session.flush()

    table_id_raw = request.form.get('table_id', 'auto')
    selected_table = None
    if table_id_raw == 'auto':
        selected_table = find_best_table(guests_count, preference_text, date, time)
        if not selected_table:
            wait = Waitlist(
                client_name=request.form.get('initiator_name') or client.full_name,
                phone=request.form.get('initiator_phone', ''),
                guests_count=guests_count,
                desired_date=date,
                desired_time=time,
                notes=f'Автоматически добавлен в лист ожидания. Пожелания: {preference_text}'
            )
            db.session.add(wait)
            db.session.commit()
            flash('Свободный стол не найден. Гость добавлен в лист ожидания.', 'warning')
            return redirect(url_for('waitlist'))
        table_id = selected_table.id
    else:
        table_id = int(table_id_raw)
        selected_table = Table.query.get(table_id)

    existing = Reservation.query.filter_by(table_id=table_id, date=date, time=time).filter(
        Reservation.booking_status.in_(['Забронирован', 'Занят'])
    ).first()
    if existing:
        flash('Этот стол уже занят на выбранные дату и время.', 'danger')
        return redirect(url_for('reservations'))

    if selected_table and selected_table.capacity < guests_count:
        flash('Вместимость выбранного стола меньше количества гостей.', 'danger')
        return redirect(url_for('reservations'))

    reservation = Reservation(
        request_no=generate_request_no(),
        date=date,
        time=time,
        guests_count=guests_count,
        table_id=table_id,
        client_id=client.id,
        initiator_name=request.form.get('initiator_name', ''),
        initiator_phone=request.form.get('initiator_phone', ''),
        initiator_email=request.form.get('initiator_email', ''),
        confirmation_status=request.form.get('confirmation_status', 'Подтверждено'),
        booking_status=request.form.get('booking_status', 'Забронирован'),
        special_requests=preference_text,
        prepayment=request.form.get('prepayment') == 'on',
        attendance_mark='Ожидается',
    )
    db.session.add(reservation)
    db.session.commit()
    flash(f'Бронирование {reservation.request_no} создано.', 'success')
    return redirect(url_for('reservations'))


@app.route('/reservation/<int:id>/attendance/<mark>')
def mark_attendance(id, mark):
    reservation = Reservation.query.get_or_404(id)
    mapping = {
        'arrived': 'Прибыл',
        'noshow': 'Неявка',
        'waiting': 'Ожидается',
    }
    reservation.attendance_mark = mapping.get(mark, 'Ожидается')
    if reservation.attendance_mark == 'Прибыл':
        reservation.booking_status = 'Занят'
    db.session.commit()
    flash(f'Статус посещения обновлен: {reservation.attendance_mark}.', 'info')
    return redirect(url_for('reservations'))


@app.route('/reservation/<int:id>/cancel', methods=['POST'])
def cancel_reservation(id):
    reservation = Reservation.query.get_or_404(id)
    reservation.booking_status = 'Отменен'
    reservation.cancellation_reason = request.form.get('cancellation_reason', 'Причина не указана')
    reservation.attendance_mark = 'Не прибыл'
    db.session.commit()
    flash('Бронирование отменено.', 'warning')
    return redirect(url_for('reservations'))


@app.route('/delete/<int:id>')
def delete(id):
    reservation = Reservation.query.get_or_404(id)
    db.session.delete(reservation)
    db.session.commit()
    flash('Бронирование удалено.', 'secondary')
    return redirect(url_for('reservations'))


@app.route('/waitlist', methods=['GET', 'POST'])
def waitlist():
    if request.method == 'POST':
        w = Waitlist(
            client_name=request.form['name'],
            phone=request.form.get('phone', ''),
            guests_count=int(request.form['guests']),
            desired_date=request.form.get('date', ''),
            desired_time=request.form['time'],
            notes=request.form.get('notes', ''),
        )
        db.session.add(w)
        db.session.commit()
        flash('Гость добавлен в лист ожидания.', 'success')
        return redirect(url_for('waitlist'))

    data = Waitlist.query.order_by(Waitlist.created_at.desc()).all()
    return render_template('waitlist.html', waitlist=data)


@app.route('/waitlist/<int:id>/delete')
def delete_waitlist(id):
    row = Waitlist.query.get_or_404(id)
    db.session.delete(row)
    db.session.commit()
    flash('Запись удалена из листа ожидания.', 'secondary')
    return redirect(url_for('waitlist'))


@app.route('/export/<entity>')
def export_entity(entity):
    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')

    if entity == 'reservations':
        writer.writerow(['Номер заявки', 'Дата', 'Время', 'Гостей', 'Стол', 'Клиент', 'Статус', 'Подтверждение', 'Предоплата', 'Отметка'])
        for r in Reservation.query.order_by(Reservation.date.desc(), Reservation.time.desc()).all():
            writer.writerow([r.request_no, r.date, r.time, r.guests_count, r.table.number if r.table else '', r.client.full_name if r.client else '', r.booking_status, r.confirmation_status, 'Да' if r.prepayment else 'Нет', r.attendance_mark])
    elif entity == 'tables':
        writer.writerow(['Номер', 'Зона', 'Вместимость', 'Особенности', 'Статус', 'Мин. заказ'])
        for t in Table.query.order_by(Table.number.asc()).all():
            writer.writerow([t.number, t.zone, t.capacity, t.features, t.status, t.min_order])
    elif entity == 'clients':
        writer.writerow(['ФИО', 'Телефон', 'Email', 'Предпочтения', 'Ограничения', 'Лояльность'])
        for c in Client.query.order_by(Client.full_name.asc()).all():
            writer.writerow([c.full_name, c.phone, c.email, c.preferences, c.restrictions, c.loyalty_status])
    elif entity == 'waitlist':
        writer.writerow(['Имя', 'Телефон', 'Гостей', 'Дата', 'Время', 'Примечания'])
        for w in Waitlist.query.order_by(Waitlist.created_at.desc()).all():
            writer.writerow([w.client_name, w.phone, w.guests_count, w.desired_date, w.desired_time, w.notes])
    else:
        return redirect(url_for('reservations'))

    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    response.headers['Content-Disposition'] = f'attachment; filename={entity}.csv'
    return response


if __name__ == '__main__':
    app.run(debug=True)
