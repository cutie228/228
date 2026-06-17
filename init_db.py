from app import app
from models import db, Table, Client, Reservation, Waitlist

with app.app_context():
    db.drop_all()
    db.create_all()

    tables = [
        Table(number='1', zone='Основной зал', capacity=2, features='у окна, романтический стол', location_note='Левая линия', status='свободен', min_order=0),
        Table(number='2', zone='Основной зал', capacity=4, features='тихая зона', location_note='Около бара', status='свободен', min_order=0),
        Table(number='3', zone='Летняя веранда', capacity=4, features='свежий воздух, у окна', location_note='Центр веранды', status='забронирован', min_order=1500),
        Table(number='4', zone='VIP-комната', capacity=6, features='тихая зона, приватность', location_note='Отдельный зал', status='свободен', min_order=5000),
        Table(number='5', zone='Основной зал', capacity=8, features='для компании, рядом сцена', location_note='Правая линия', status='на уборке', min_order=3000),
    ]

    clients = [
        Client(full_name='Иван Иванов', phone='+7 999 111-22-33', email='ivan@example.com', preferences='стол у окна, паста', restrictions='без орехов', loyalty_status='Silver', visit_history='4 визита за последние 2 месяца'),
        Client(full_name='Анна Петрова', phone='+7 999 444-55-66', email='anna@example.com', preferences='тихая зона, рыбное меню', restrictions='без лактозы', loyalty_status='Gold', visit_history='8 визитов, часто празднует семейные события'),
        Client(full_name='Сергей Смирнов', phone='+7 999 777-88-99', email='sergey@example.com', preferences='VIP-комната', restrictions='без глютена', loyalty_status='VIP', visit_history='12 визитов, корпоративные ужины'),
    ]

    db.session.add_all(tables + clients)
    db.session.commit()

    reservations = [
        Reservation(request_no='BRN-20260423-001', date='2026-04-24', time='19:00', guests_count=2, table_id=tables[0].id, client_id=clients[0].id,
                    initiator_name='Иван Иванов', initiator_phone=clients[0].phone, initiator_email=clients[0].email,
                    confirmation_status='Подтверждено', booking_status='Забронирован', special_requests='Годовщина, стол у окна', prepayment=True, attendance_mark='Ожидается'),
        Reservation(request_no='BRN-20260423-002', date='2026-04-24', time='20:00', guests_count=4, table_id=tables[2].id, client_id=clients[1].id,
                    initiator_name='Анна Петрова', initiator_phone=clients[1].phone, initiator_email=clients[1].email,
                    confirmation_status='Подтверждено', booking_status='Забронирован', special_requests='Детский стульчик', prepayment=False, attendance_mark='Ожидается'),
        Reservation(request_no='BRN-20260423-003', date='2026-04-25', time='18:30', guests_count=6, table_id=tables[3].id, client_id=clients[2].id,
                    initiator_name='Сергей Смирнов', initiator_phone=clients[2].phone, initiator_email=clients[2].email,
                    confirmation_status='Подтверждено', booking_status='Занят', special_requests='Аллергия на орехи', prepayment=True, attendance_mark='Прибыл'),
    ]

    waitlist = [
        Waitlist(client_name='Мария Орлова', phone='+7 900 123-45-67', guests_count=3, desired_date='2026-04-24', desired_time='21:00', notes='Нужен стол в тихой зоне'),
    ]

    db.session.add_all(reservations + waitlist)
    db.session.commit()
    print('Новая база данных создана и заполнена тестовыми данными.')
