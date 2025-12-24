import os
import logging
import threading
import time
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_admin import Admin
from flask_admin.contrib.sqla import ModelView
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import json
import sys

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Создаем Flask приложение
app = Flask(__name__)

# ВАШИ ДАННЫЕ
app.config['SECRET_KEY'] = 'suvtekin-secret-key-2024-muha-muhamed'
TELEGRAM_TOKEN = '8586126815:AAHAGyah7Oz-8mHzUcFvRcHV3Dsug3sPT4g'
TELEGRAM_ADMIN_ID = '6349730260'

# База данных
database_url = os.getenv('DATABASE_URL')
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///cars.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Импортируем и инициализируем базу данных
from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy(app)

# Модели базы данных
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    telegram_id = db.Column(db.String(50))
    role = db.Column(db.String(20), default='user')
    permissions = db.Column(db.Text, default='{}')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_permissions(self):
        return json.loads(self.permissions) if self.permissions else {}
    
    def set_permissions(self, perms):
        self.permissions = json.dumps(perms)
    
    def is_authenticated(self):
        return True
    
    def is_active(self):
        return True
    
    def is_anonymous(self):
        return False
    
    def get_id(self):
        return str(self.id)

# Модель для брендов
class Brand(db.Model):
    __tablename__ = 'brands'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return self.name

# Модель для моделей автомобилей
class CarModel(db.Model):
    __tablename__ = 'car_models'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    brand_id = db.Column(db.Integer, db.ForeignKey('brands.id'))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    brand = db.relationship('Brand', backref='models')
    
    def __repr__(self):
        return f"{self.name}"

# Модель для менеджеров
class Manager(db.Model):
    __tablename__ = 'managers'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    telegram_username = db.Column(db.String(100))
    phone = db.Column(db.String(50))
    email = db.Column(db.String(100))
    language = db.Column(db.String(10), default='ru')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return self.name

class Car(db.Model):
    __tablename__ = 'cars'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    price_usd = db.Column(db.Float, nullable=False)
    price_category_id = db.Column(db.Integer, db.ForeignKey('price_categories.id'))
    brand_id = db.Column(db.Integer, db.ForeignKey('brands.id'))
    model_id = db.Column(db.Integer, db.ForeignKey('car_models.id'))
    year = db.Column(db.Integer)
    mileage_km = db.Column(db.Integer)
    fuel_type = db.Column(db.String(50))
    transmission = db.Column(db.String(50))
    color = db.Column(db.String(50))
    engine_capacity = db.Column(db.Float)
    photo_urls = db.Column(db.Text, default='[]')
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    price_category = db.relationship('PriceCategory', backref='cars')
    brand = db.relationship('Brand', backref='cars')
    model = db.relationship('CarModel', backref='cars')
    
    def __repr__(self):
        return f'<Car {self.title}>'
    
    def get_photo_urls(self):
        return json.loads(self.photo_urls) if self.photo_urls else []
    
    def set_photo_urls(self, urls):
        self.photo_urls = json.dumps(urls)

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    car_id = db.Column(db.Integer, db.ForeignKey('cars.id'))
    telegram_user_id = db.Column(db.String(50))
    telegram_username = db.Column(db.String(100))
    telegram_first_name = db.Column(db.String(100))
    telegram_last_name = db.Column(db.String(100))
    full_name = db.Column(db.String(200))
    phone = db.Column(db.String(50))
    email = db.Column(db.String(100))
    message = db.Column(db.Text)
    status = db.Column(db.String(20), default='new')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    car = db.relationship('Car', backref='orders')

# Новая модель для заявок на продажу машины
class SellRequest(db.Model):
    __tablename__ = 'sell_requests'
    
    id = db.Column(db.Integer, primary_key=True)
    telegram_user_id = db.Column(db.String(50))
    telegram_username = db.Column(db.String(100))
    telegram_first_name = db.Column(db.String(100))
    telegram_last_name = db.Column(db.String(100))
    
    # Данные автомобиля
    car_brand = db.Column(db.String(100))
    car_model = db.Column(db.String(100))
    car_year = db.Column(db.Integer)
    car_mileage = db.Column(db.Integer)
    car_price = db.Column(db.Float)
    car_description = db.Column(db.Text)
    car_photos = db.Column(db.Text, default='[]')
    
    # Контактные данные
    full_name = db.Column(db.String(200))
    phone = db.Column(db.String(50))
    email = db.Column(db.String(100))
    
    # Статус
    status = db.Column(db.String(20), default='new')  # new, contacted, completed, rejected
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def get_car_photos(self):
        return json.loads(self.car_photos) if self.car_photos else []
    
    def set_car_photos(self, urls):
        self.car_photos = json.dumps(urls)

class PriceCategory(db.Model):
    __tablename__ = 'price_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    min_price_usd = db.Column(db.Float)
    max_price_usd = db.Column(db.Float)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return self.name

# Инициализация базы данных
def init_database():
    with app.app_context():
        db.create_all()
        
        # Создаем админа
        if not User.query.filter_by(username='muha').first():
            admin_user = User(
                username='muha',
                password=generate_password_hash('muhamed'),
                role='admin'
            )
            db.session.add(admin_user)
            logger.info("✅ Создан пользователь admin: muha")
        
        # Создаем ценовые категории
        categories = [
            ('0-3000$', 0, 3000),
            ('3000-6000$', 3000, 6000),
            ('6000-10000$', 6000, 10000),
            ('10000-20000$', 10000, 20000),
            ('20000+$', 20000, 1000000)
        ]
        
        for name, min_p, max_p in categories:
            if not PriceCategory.query.filter_by(name=name).first():
                category = PriceCategory(
                    name=name,
                    min_price_usd=min_p,
                    max_price_usd=max_p,
                    is_active=True
                )
                db.session.add(category)
        
        # Создаем бренды
        brands = ['Toyota', 'Honda', 'BMW', 'Mercedes-Benz', 'Chevrolet', 'Mazda', 'Ford', 'Hyundai', 'Kia']
        for brand_name in brands:
            if not Brand.query.filter_by(name=brand_name).first():
                brand = Brand(name=brand_name)
                db.session.add(brand)
        
        # Создаем модели
        car_models = [
            ('Camry', 'Toyota'),
            ('Corolla', 'Toyota'),
            ('RAV4', 'Toyota'),
            ('Civic', 'Honda'),
            ('Accord', 'Honda'),
            ('CR-V', 'Honda'),
            ('X5', 'BMW'),
            ('X6', 'BMW'),
            ('3 Series', 'BMW'),
            ('Malibu', 'Chevrolet'),
            ('Camaro', 'Chevrolet'),
            ('CX-5', 'Mazda'),
            ('Mazda3', 'Mazda'),
            ('Mazda6', 'Mazda')
        ]
        
        for model_name, brand_name in car_models:
            brand = Brand.query.filter_by(name=brand_name).first()
            if brand and not CarModel.query.filter_by(name=model_name, brand_id=brand.id).first():
                car_model = CarModel(name=model_name, brand_id=brand.id)
                db.session.add(car_model)
        
        # Создаем менеджера по умолчанию
        if not Manager.query.first():
            manager = Manager(
                name='Мухаммед',
                telegram_username='muhamed',
                phone='+996 555 123 456',
                email='info@suvtekin.kg'
            )
            db.session.add(manager)
        
        db.session.commit()
        logger.info("✅ База данных инициализирована")

# Инициализируем базу данных
init_database()

# Настройка Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Импортируем WTForms для кастомных полей
from wtforms import TextAreaField, SelectField, StringField, FloatField, IntegerField
from wtforms.validators import DataRequired

# Кастомная ModelView для автомобилей
class CarModelView(ModelView):
    column_list = ['id', 'title', 'price_usd', 'mileage_km', 'brand', 'model', 'year', 'is_active']
    column_searchable_list = ['title']
    column_filters = ['year', 'is_active']
    column_labels = {
        'price_usd': 'Цена ($)',
        'mileage_km': 'Пробег (км)'
    }
    
    # Кастомные поля
    form_extra_fields = {
        'photos_text': TextAreaField('Фотографии (по одной на строке)'),
    }
    
    form_columns = ['title', 'description', 'price_usd', 'price_category', 'brand', 'model', 
                   'year', 'mileage_km', 'fuel_type', 'transmission', 'color', 
                   'engine_capacity', 'photos_text', 'is_active']
    
    def on_model_change(self, form, model, is_created):
        # Обрабатываем несколько фотографий
        if hasattr(form, 'photos_text') and form.photos_text.data:
            urls = [url.strip() for url in form.photos_text.data.split('\n') if url.strip()]
            model.set_photo_urls(urls)
        elif is_created and not model.photo_urls:
            model.photo_urls = '[]'
        
        # Автоматически формируем заголовок
        if model.brand and model.model and model.year:
            model.title = f"{model.brand.name} {model.model.name} {model.year}"
    
    def on_form_prefill(self, form, id):
        # Предзаполняем поле фотографий
        car = Car.query.get(id)
        if car and car.photo_urls:
            urls = car.get_photo_urls()
            form.photos_text.data = '\n'.join(urls)
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

class BrandModelView(ModelView):
    column_list = ['id', 'name', 'is_active']
    form_columns = ['name', 'is_active']
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

class CarModelModelView(ModelView):
    column_list = ['id', 'name', 'brand', 'is_active']
    form_columns = ['name', 'brand', 'is_active']
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

class ManagerModelView(ModelView):
    column_list = ['id', 'name', 'telegram_username', 'phone', 'email', 'language', 'is_active']
    column_searchable_list = ['name', 'telegram_username']
    form_columns = ['name', 'telegram_username', 'phone', 'email', 'language', 'is_active']
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

class OrderModelView(ModelView):
    column_list = ['id', 'car', 'full_name', 'phone', 'status', 'created_at']
    column_filters = ['status']
    column_searchable_list = ['full_name', 'phone']
    form_columns = ['status', 'phone', 'full_name', 'email', 'message']
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

# Модель для заявок на продажу
class SellRequestModelView(ModelView):
    column_list = ['id', 'car_brand', 'car_model', 'car_year', 'car_price', 'phone', 'status', 'created_at']
    column_filters = ['status']
    column_searchable_list = ['car_brand', 'car_model', 'phone']
    form_columns = ['status', 'notes', 'phone', 'full_name', 'email']
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

class UserModelView(ModelView):
    column_list = ['id', 'username', 'role', 'telegram_id', 'created_at']
    form_columns = ['username', 'password', 'role', 'telegram_id']
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))
    
    def on_model_change(self, form, model, is_created):
        if form.password.data:
            model.password = generate_password_hash(form.password.data)

class PriceCategoryModelView(ModelView):
    column_list = ['id', 'name', 'min_price_usd', 'max_price_usd', 'is_active']
    column_labels = {
        'min_price_usd': 'Мин цена ($)',
        'max_price_usd': 'Макс цена ($)'
    }
    form_columns = ['name', 'min_price_usd', 'max_price_usd', 'is_active']
    
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'
    
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for('login'))

# Создаем админку
admin = Admin(app, name='Suvtekin Auto', template_mode='bootstrap3')
admin.add_view(CarModelView(Car, db.session, name='Автомобили'))
admin.add_view(OrderModelView(Order, db.session, name='Заказы'))
admin.add_view(SellRequestModelView(SellRequest, db.session, name='Заявки на продажу'))
admin.add_view(PriceCategoryModelView(PriceCategory, db.session, name='Категории цен'))
admin.add_view(BrandModelView(Brand, db.session, name='Бренды'))
admin.add_view(CarModelModelView(CarModel, db.session, name='Модели'))
admin.add_view(ManagerModelView(Manager, db.session, name='Менеджеры'))
admin.add_view(UserModelView(User, db.session, name='Пользователи'))

# Роуты
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('admin.index'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Успешный вход!', 'success')
            return redirect(url_for('admin.index'))
        else:
            flash('Неверное имя пользователя или пароль', 'danger')
    
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Вход - Suvtekin Auto</title>
        <style>
            body { font-family: Arial; background: #f5f5f5; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
            .login-container { background: white; padding: 40px; border-radius: 10px; box-shadow: 0 5px 20px rgba(0,0,0,0.1); width: 100%; max-width: 400px; }
            h2 { color: #333; text-align: center; margin-bottom: 10px; }
            p { color: #666; text-align: center; margin-bottom: 30px; }
            .form-group { margin-bottom: 20px; }
            label { display: block; margin-bottom: 5px; color: #555; }
            input { width: 100%; padding: 12px; border: 1px solid #ddd; border-radius: 5px; box-sizing: border-box; }
            button { background: #007bff; color: white; border: none; padding: 12px 20px; border-radius: 5px; width: 100%; cursor: pointer; font-size: 16px; }
            button:hover { background: #0056b3; }
            .alert { padding: 10px; border-radius: 5px; margin-bottom: 20px; }
            .alert-success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
            .alert-danger { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
            .demo-creds { background: #e9ecef; padding: 10px; border-radius: 5px; margin-top: 20px; font-size: 14px; }
        </style>
    </head>
    <body>
        <div class="login-container">
            <h2>🚗 Suvtekin Auto</h2>
            <p>Панель управления автосалоном</p>
            
            <form method="POST">
                <div class="form-group">
                    <label for="username">Логин</label>
                    <input type="text" id="username" name="username" value="muha" required>
                </div>
                
                <div class="form-group">
                    <label for="password">Пароль</label>
                    <input type="password" id="password" name="password" value="muhamed" required>
                </div>
                
                <button type="submit">Войти в систему</button>
            </form>
            
            <div class="demo-creds">
                <strong>Тестовые данные:</strong><br>
                Логин: <strong>muha</strong><br>
                Пароль: <strong>muhamed</strong>
            </div>
        </div>
    </body>
    </html>
    '''

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы', 'success')
    return redirect(url_for('login'))

# ПРОСТОЙ TELEGRAM БОТ С ВЫБОРОМ ЯЗЫКА
def telegram_bot_simple():
    """Упрощенный Telegram бот с выбором языка"""
    try:
        import requests
        
        logger.info("🤖 Запуск Telegram бота с выбором языка...")
        
        # Базовый URL API Telegram
        BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
        
        # Словари для языков
        TEXTS = {
            'ru': {
                'choose_language': 'Выберите язык / Tilni tanlang',
                'language_chosen': 'Язык выбран: Русский',
                'welcome': '🚗 Добро пожаловать в Suvtekin Auto!',
                'help': '📋 Помощь:\n\n1. Посмотреть автомобили\n2. Выбрать категорию цен\n3. Выбрать по бренду\n4. Связаться с менеджером\n5. Продать машину\n6. Помощь',
                'main_menu': 'Главное меню:',
                'show_cars': '🚗 Посмотреть автомобили',
                'price_categories': '💰 Выбрать категорию цен',
                'select_by_brand': '🏭 Выбрать по бренду',
                'contact_manager': '📞 Связаться с менеджером',
                'sell_car': '💰 Продать машину',
                'help_btn': 'ℹ️ Помощь',
                'no_cars': '🚗 Автомобилей нет в наличии',
                'car_info': '🚗 *{title}*\n\n💰 *Цена:* ${price:,.0f}\n📏 *Пробег:* {mileage:,} км\n🏭 *Марка:* {brand}\n📅 *Год:* {year}\n⛽ *Топливо:* {fuel}\n⚙️ *КПП:* {transmission}\n🎨 *Цвет:* {color}\n🔧 *Объем двигателя:* {engine} л\n\n{description}',
                'order_btn': '🛒 Заказать',
                'order_phone': '📞 Пожалуйста, введите ваш номер телефона для связи:',
                'order_success': '✅ Заказ оформлен!\n\nМенеджер свяжется с вами в течение 15 минут.',
                'choose_category': '💰 Выберите категорию цен:',
                'choose_brand': '🏭 Выберите бренд:',
                'choose_model': '🚘 Выберите модель:',
                'managers': '📞 Наши менеджеры:\n\n{managers}',
                'sell_car_welcome': '💰 Хотите продать свой автомобиль?\n\nПожалуйста, ответьте на несколько вопросов:',
                'sell_car_brand': 'Введите марку вашего автомобиля (например: Toyota):',
                'sell_car_model': 'Введите модель вашего автомобиля (например: Camry):',
                'sell_car_year': 'Введите год выпуска автомобиля:',
                'sell_car_mileage': 'Введите пробег автомобиля (в км):',
                'sell_car_price': 'Введите желаемую цену ($):',
                'sell_car_description': 'Опишите состояние автомобиля:',
                'sell_car_phone': 'Введите ваш номер телефона для связи:',
                'sell_car_success': '✅ Заявка на продажу отправлена!\n\nНаш менеджер свяжется с вами в течение 15 минут.',
                'next': '➡️ Далее',
                'prev': '⬅️ Назад',
                'back': '🔙 Назад',
                'cancel': '❌ Отмена',
                'page': 'Страница',
                'navigation': 'Навигация:',
                'no_brands': 'Бренды не найдены',
                'all_brands': 'Все бренды',
                'all_models': 'Все модели'
            },
            'uz': {
                'choose_language': 'Tilni tanlang / Выберите язык',
                'language_chosen': 'Til tanlandi: O\'zbek',
                'welcome': '🚗 Suvtekin Auto ga xush kelibsiz!',
                'help': '📋 Yordam:\n\n1. Avtomobillarni ko\'rish\n2. Narx kategoriyasini tanlash\n3. Brend bo\'yicha tanlash\n4. Menejer bilan bog\'lanish\n5. Avtomobil sotish\n6. Yordam',
                'main_menu': 'Asosiy menyu:',
                'show_cars': '🚗 Avtomobillarni ko\'rish',
                'price_categories': '💰 Narx kategoriyasini tanlash',
                'select_by_brand': '🏭 Brend bo\'yicha tanlash',
                'contact_manager': '📞 Menejer bilan bog\'lanish',
                'sell_car': '💰 Avtomobil sotish',
                'help_btn': 'ℹ️ Yordam',
                'no_cars': '🚗 Mavjud avtomobillar yo\'q',
                'car_info': '🚗 *{title}*\n\n💰 *Narx:* ${price:,.0f}\n📏 *Yurgan:* {mileage:,} km\n🏭 *Brend:* {brand}\n📅 *Yil:* {year}\n⛽ *Yoqilg\'i:* {fuel}\n⚙️ *Uzatma:* {transmission}\n🎨 *Rang:* {color}\n🔧 *Dvigatel hajmi:* {engine} l\n\n{description}',
                'order_btn': '🛒 Buyurtma',
                'order_phone': '📞 Iltimos, aloqa uchun telefon raqamingizni kiriting:',
                'order_success': '✅ Buyurtma rasmiylashtirildi!\n\nMenejer 15 daqiqa ichida siz bilan bog\'lanadi.',
                'choose_category': '💰 Narx kategoriyasini tanlang:',
                'choose_brand': '🏭 Brendni tanlang:',
                'choose_model': '🚘 Modelni tanlang:',
                'managers': '📞 Bizning menejerlarimiz:\n\n{managers}',
                'sell_car_welcome': '💰 Avtomobilingizni sotmoqchimisiz?\n\nIltimos, bir necha savollarga javob bering:',
                'sell_car_brand': 'Avtomobilingiz brendini kiriting (masalan: Toyota):',
                'sell_car_model': 'Avtomobilingiz modelini kiriting (masalan: Camry):',
                'sell_car_year': 'Avtomobil ishlab chiqarilgan yilini kiriting:',
                'sell_car_mileage': 'Avtomobil yurg\'an masofasini kiriting (km):',
                'sell_car_price': 'Istalgan narxni kiriting ($):',
                'sell_car_description': 'Avtomobil holatini tasvirlang:',
                'sell_car_phone': 'Aloqa uchun telefon raqamingizni kiriting:',
                'sell_car_success': '✅ Sotish uchun ariza yuborildi!\n\nBizning menejer 15 daqiqa ichida siz bilan bog\'lanadi.',
                'next': '➡️ Keyingi',
                'prev': '⬅️ Oldingi',
                'back': '🔙 Orqaga',
                'cancel': '❌ Bekor qilish',
                'page': 'Sahifa',
                'navigation': 'Navigatsiya:',
                'no_brands': 'Brendlar topilmadi',
                'all_brands': 'Barcha brendlar',
                'all_models': 'Barcha modellar'
            }
        }
        
        # Глобальные словари для состояний пользователей
        user_languages = {}
        user_states = {}
        user_sell_data = {}
        user_car_pages = {}
        
        def get_language(chat_id):
            return user_languages.get(chat_id, 'ru')
        
        def t(chat_id, key):
            return TEXTS[get_language(chat_id)][key]
        
        # Получаем обновления
        def get_updates(offset=None):
            url = f"{BASE_URL}/getUpdates"
            params = {'timeout': 30, 'offset': offset}
            response = requests.get(url, params=params, timeout=35)
            return response.json()
        
        # Отправляем сообщение
        def send_message(chat_id, text, reply_markup=None, parse_mode='Markdown'):
            url = f"{BASE_URL}/sendMessage"
            params = {'chat_id': chat_id, 'text': text, 'parse_mode': parse_mode}
            if reply_markup:
                params['reply_markup'] = json.dumps(reply_markup)
            response = requests.post(url, params=params, timeout=10)
            return response.json()
        
        # Отправляем фото
        def send_photo(chat_id, photo_url, caption, reply_markup=None, parse_mode='Markdown'):
            url = f"{BASE_URL}/sendPhoto"
            params = {'chat_id': chat_id, 'photo': photo_url, 'caption': caption, 'parse_mode': parse_mode}
            if reply_markup:
                params['reply_markup'] = json.dumps(reply_markup)
            response = requests.post(url, params=params, timeout=10)
            return response.json()
        
        # Редактируем сообщение
        def edit_message(chat_id, message_id, text, reply_markup=None, parse_mode='Markdown'):
            url = f"{BASE_URL}/editMessageText"
            params = {
                'chat_id': chat_id,
                'message_id': message_id,
                'text': text,
                'parse_mode': parse_mode
            }
            if reply_markup:
                params['reply_markup'] = json.dumps(reply_markup)
            response = requests.post(url, params=params, timeout=10)
            return response.json()
        
        # Создаем меню выбора языка
        def get_language_menu():
            return {
                'keyboard': [
                    ['🇷🇺 Русский', '🇺🇿 O\'zbek']
                ],
                'resize_keyboard': True,
                'one_time_keyboard': True
            }
        
        # Создаем главное меню
        def get_main_menu(chat_id):
            keyboard = [
                [t(chat_id, 'show_cars'), t(chat_id, 'price_categories')],
                [t(chat_id, 'select_by_brand'), t(chat_id, 'contact_manager')],
                [t(chat_id, 'sell_car'), t(chat_id, 'help_btn')]
            ]
            return {
                'keyboard': keyboard,
                'resize_keyboard': True,
                'one_time_keyboard': False
            }
        
        # Меню отмены
        def get_cancel_menu(chat_id):
            return {
                'keyboard': [[t(chat_id, 'cancel')]],
                'resize_keyboard': True,
                'one_time_keyboard': True
            }
        
        # Меню навигации для автомобилей
        def get_car_navigation(chat_id, current_page, total_pages):
            keyboard = []
            if current_page > 0:
                keyboard.append({'text': t(chat_id, 'prev'), 'callback_data': f'car_prev_{current_page}'})
            if current_page < total_pages - 1:
                keyboard.append({'text': t(chat_id, 'next'), 'callback_data': f'car_next_{current_page}'})
            
            keyboard.append({'text': t(chat_id, 'back'), 'callback_data': 'back_to_menu'})
            
            return {
                'inline_keyboard': [keyboard] if keyboard else []
            }
        
        # Кнопка для заказа
        def get_order_button(chat_id, car_id):
            return {
                'inline_keyboard': [[
                    {'text': t(chat_id, 'order_btn'), 'callback_data': f'order_{car_id}'}
                ]]
            }
        
        # Меню категорий цен
        def get_category_menu(chat_id):
            with app.app_context():
                categories = PriceCategory.query.filter_by(is_active=True).all()
                keyboard = []
                
                for category in categories:
                    count = Car.query.filter(
                        Car.price_usd >= category.min_price_usd,
                        Car.price_usd <= category.max_price_usd,
                        Car.is_active == True
                    ).count()
                    keyboard.append([{'text': f"{category.name} ({count})", 
                                    'callback_data': f'category_{category.id}'}])
                
                keyboard.append([{'text': t(chat_id, 'back'), 'callback_data': 'back_to_menu'}])
                
                return {'inline_keyboard': keyboard}
        
        # Меню брендов
        def get_brand_menu(chat_id):
            with app.app_context():
                brands = Brand.query.filter_by(is_active=True).all()
                keyboard = []
                
                for brand in brands:
                    count = Car.query.filter_by(brand_id=brand.id, is_active=True).count()
                    keyboard.append([{'text': f"{brand.name} ({count})", 
                                    'callback_data': f'brand_{brand.id}'}])
                
                keyboard.append([{'text': t(chat_id, 'back'), 'callback_data': 'back_to_menu'}])
                
                return {'inline_keyboard': keyboard}
        
        # Меню моделей
        def get_model_menu(chat_id, brand_id):
            with app.app_context():
                brand = Brand.query.get(brand_id)
                if not brand:
                    return {'inline_keyboard': []}
                
                models = CarModel.query.filter_by(brand_id=brand_id, is_active=True).all()
                keyboard = []
                
                for model in models:
                    count = Car.query.filter_by(model_id=model.id, is_active=True).count()
                    keyboard.append([{'text': f"{model.name} ({count})", 
                                    'callback_data': f'model_{model.id}'}])
                
                keyboard.append([{'text': t(chat_id, 'back'), 'callback_data': 'back_to_menu'}])
                
                return {'inline_keyboard': keyboard}
        
        # Обработка команды /start
        def handle_start(chat_id, username, first_name):
            user_languages.pop(chat_id, None)
            user_states.pop(chat_id, None)
            user_sell_data.pop(chat_id, None)
            
            message = TEXTS['ru']['choose_language'] + '\n\n' + TEXTS['uz']['choose_language']
            send_message(chat_id, message, get_language_menu())
        
        # Обработка выбора языка
        def handle_language_selection(chat_id, language):
            user_languages[chat_id] = language
            
            welcome_msg = TEXTS[language]['welcome']
            send_message(chat_id, welcome_msg, get_main_menu(chat_id))
        
        # Показываем автомобили (по 2 на страницу)
        def show_cars(chat_id, page=0, category_id=None, brand_id=None, model_id=None):
            with app.app_context():
                # Определяем запрос
                cars_query = Car.query.filter_by(is_active=True)
                
                if category_id:
                    category = PriceCategory.query.get(category_id)
                    if category:
                        cars_query = cars_query.filter(
                            Car.price_usd >= category.min_price_usd,
                            Car.price_usd <= category.max_price_usd
                        )
                
                if brand_id:
                    cars_query = cars_query.filter_by(brand_id=brand_id)
                
                if model_id:
                    cars_query = cars_query.filter_by(model_id=model_id)
                
                cars = cars_query.order_by(Car.created_at.desc()).all()
                
                if not cars:
                    send_message(chat_id, t(chat_id, 'no_cars'), get_main_menu(chat_id))
                    return
                
                # Разбиваем на страницы по 2 автомобиля
                cars_per_page = 2
                total_pages = (len(cars) + cars_per_page - 1) // cars_per_page
                
                if page >= total_pages:
                    page = total_pages - 1
                
                start_idx = page * cars_per_page
                end_idx = start_idx + cars_per_page
                current_cars = cars[start_idx:end_idx]
                
                # Сохраняем состояние
                user_states[chat_id] = {
                    'action': 'view_cars',
                    'page': page,
                    'category_id': category_id,
                    'brand_id': brand_id,
                    'model_id': model_id
                }
                
                # Отправляем заголовок
                title = f"📄 {t(chat_id, 'page')}: {page + 1}/{total_pages}"
                if category_id:
                    category = PriceCategory.query.get(category_id)
                    if category:
                        title = f"💰 {category.name}\n" + title
                
                send_message(chat_id, title)
                
                # Отправляем автомобили
                for car in current_cars:
                    brand_name = car.brand.name if car.brand else ""
                    model_name = car.model.name if car.model else ""
                    
                    caption = t(chat_id, 'car_info').format(
                        title=car.title,
                        price=car.price_usd,
                        mileage=car.mileage_km,
                        brand=brand_name,
                        year=car.year,
                        fuel=car.fuel_type,
                        transmission=car.transmission,
                        color=car.color,
                        engine=car.engine_capacity,
                        description=car.description or ''
                    )
                    
                    photo_urls = car.get_photo_urls()
                    if photo_urls:
                        send_photo(chat_id, photo_urls[0], caption, get_order_button(chat_id, car.id))
                    else:
                        send_message(chat_id, caption, get_order_button(chat_id, car.id))
                
                # Отправляем навигацию
                if total_pages > 1:
                    send_message(chat_id, t(chat_id, 'navigation'), 
                                get_car_navigation(chat_id, page, total_pages))
        
        # Показываем меню категорий
        def show_categories(chat_id):
            send_message(chat_id, t(chat_id, 'choose_category'), get_category_menu(chat_id))
        
        # Показываем меню брендов
        def show_brands(chat_id):
            send_message(chat_id, t(chat_id, 'choose_brand'), get_brand_menu(chat_id))
        
        # Показываем менеджеров
        def show_managers(chat_id):
            with app.app_context():
                managers = Manager.query.filter_by(is_active=True).all()
                
                if not managers:
                    # Если нет активных менеджеров, показываем дефолтного
                    message = t(chat_id, 'managers').format(
                        managers="👨‍💼 Мухаммед\n📞 +996 555 123 456\n📧 info@suvtekin.kg"
                    )
                else:
                    managers_text = ""
                    for i, manager in enumerate(managers, 1):
                        managers_text += f"👨‍💼 {manager.name}\n"
                        if manager.telegram_username:
                            managers_text += f"📞 @{manager.telegram_username}\n"
                        if manager.phone:
                            managers_text += f"📱 {manager.phone}\n"
                        if manager.email:
                            managers_text += f"📧 {manager.email}\n"
                        managers_text += "\n"
                    
                    message = t(chat_id, 'managers').format(managers=managers_text.strip())
                
                send_message(chat_id, message, get_main_menu(chat_id))
        
        # Начинаем процесс продажи машины
        def start_sell_car(chat_id):
            user_states[chat_id] = {'action': 'sell_car', 'step': 1}
            user_sell_data[chat_id] = {}
            
            send_message(chat_id, t(chat_id, 'sell_car_welcome'), get_cancel_menu(chat_id))
            send_message(chat_id, t(chat_id, 'sell_car_brand'))
        
        # Обработка заказа с запросом телефона
        def start_order_with_phone(chat_id, car_id):
            user_states[chat_id] = {'action': 'order_with_phone', 'car_id': car_id}
            send_message(chat_id, t(chat_id, 'order_phone'), get_cancel_menu(chat_id))
        
        # Завершение заказа
        def complete_order(chat_id, car_id, phone, username, first_name):
            with app.app_context():
                car = Car.query.get(car_id)
                if not car:
                    send_message(chat_id, '❌ Автомобиль не найден!', get_main_menu(chat_id))
                    return
                
                # Сохраняем заказ
                order = Order(
                    car_id=car.id,
                    telegram_user_id=chat_id,
                    telegram_username=username,
                    telegram_first_name=first_name,
                    full_name=f"{first_name}",
                    phone=phone,
                    status='new'
                )
                
                db.session.add(order)
                db.session.commit()
                
                # Отправляем подтверждение пользователю
                message = f"{t(chat_id, 'order_success')}\n"
                send_message(chat_id, message, get_main_menu(chat_id))
                
                # Уведомляем админа
                try:
                    admin_message = f"📥 НОВЫЙ ЗАКАЗ!\n\n"
                    admin_message += f"Автомобиль: {car.title}\n"
                    admin_message += f"Цена: ${car.price_usd:,.0f}\n"
                    admin_message += f"Клиент: @{username}\n"
                    admin_message += f"Телефон: {phone}\n"
                    admin_message += f"ID: {chat_id}\n"
                    admin_message += f"Имя: {first_name}\n"
                    admin_message += f"ID заказа: {order.id}"
                    
                    send_message(TELEGRAM_ADMIN_ID, admin_message)
                    logger.info(f"✅ Отправлено уведомление админу о заказе {order.id}")
                except Exception as e:
                    logger.error(f"❌ Ошибка уведомления админа: {e}")
        
        # Завершение заявки на продажу
        def complete_sell_request(chat_id, username, first_name):
            with app.app_context():
                data = user_sell_data.get(chat_id, {})
                
                # Сохраняем заявку на продажу
                sell_request = SellRequest(
                    telegram_user_id=chat_id,
                    telegram_username=username,
                    telegram_first_name=first_name,
                    telegram_last_name="",
                    
                    car_brand=data.get('brand', ''),
                    car_model=data.get('model', ''),
                    car_year=data.get('year'),
                    car_mileage=data.get('mileage'),
                    car_price=data.get('price'),
                    car_description=data.get('description', ''),
                    
                    full_name="",
                    phone=data.get('phone', ''),
                    email="",
                    
                    status='new'
                )
                
                db.session.add(sell_request)
                db.session.commit()
                
                # Очищаем данные
                user_sell_data.pop(chat_id, None)
                user_states.pop(chat_id, None)
                
                # Отправляем подтверждение
                send_message(chat_id, t(chat_id, 'sell_car_success'), get_main_menu(chat_id))
                
                # Уведомляем админа
                try:
                    admin_message = f"💰 НОВАЯ ЗАЯВКА НА ПРОДАЖУ!\n\n"
                    admin_message += f"Марка: {data.get('brand', '')}\n"
                    admin_message += f"Модель: {data.get('model', '')}\n"
                    admin_message += f"Год: {data.get('year', '')}\n"
                    admin_message += f"Пробег: {data.get('mileage', '')} км\n"
                    admin_message += f"Цена: ${data.get('price', 0):,.0f}\n"
                    admin_message += f"Описание: {data.get('description', '')}\n"
                    admin_message += f"Телефон: {data.get('phone', '')}\n"
                    admin_message += f"Клиент: @{username}\n"
                    admin_message += f"ID: {chat_id}\n\n"
                    admin_message += f"ID заявки: {sell_request.id}"
                    
                    send_message(TELEGRAM_ADMIN_ID, admin_message)
                    logger.info(f"✅ Отправлено уведомление админу о заявке на продажу {sell_request.id}")
                except Exception as e:
                    logger.error(f"❌ Ошибка уведомления админа: {e}")
        
        # Обработка callback запросов
        def handle_callback_query(callback_query):
            try:
                data = callback_query['data']
                chat_id = callback_query['message']['chat']['id']
                message_id = callback_query['message']['message_id']
                username = callback_query['from'].get('username', '')
                first_name = callback_query['from'].get('first_name', '')
                
                if data == 'back_to_menu':
                    # Удаляем состояние
                    user_states.pop(chat_id, None)
                    user_sell_data.pop(chat_id, None)
                    
                    # Показываем главное меню
                    send_message(chat_id, t(chat_id, 'main_menu'), get_main_menu(chat_id))
                
                elif data.startswith('order_'):
                    car_id = int(data.split('_')[1])
                    start_order_with_phone(chat_id, car_id)
                
                elif data.startswith('category_'):
                    category_id = int(data.split('_')[1])
                    show_cars(chat_id, 0, category_id=category_id)
                
                elif data.startswith('brand_'):
                    brand_id = int(data.split('_')[1])
                    show_cars(chat_id, 0, brand_id=brand_id)
                
                elif data.startswith('model_'):
                    model_id = int(data.split('_')[1])
                    show_cars(chat_id, 0, model_id=model_id)
                
                elif data.startswith('car_prev_'):
                    page = int(data.split('_')[2])
                    state = user_states.get(chat_id, {})
                    show_cars(chat_id, page - 1, 
                             state.get('category_id'), 
                             state.get('brand_id'), 
                             state.get('model_id'))
                
                elif data.startswith('car_next_'):
                    page = int(data.split('_')[2])
                    state = user_states.get(chat_id, {})
                    show_cars(chat_id, page + 1, 
                             state.get('category_id'), 
                             state.get('brand_id'), 
                             state.get('model_id'))
                
                # Отвечаем на callback
                url = f"{BASE_URL}/answerCallbackQuery"
                params = {'callback_query_id': callback_query['id']}
                requests.post(url, params=params)
                
            except Exception as e:
                logger.error(f"❌ Ошибка обработки callback: {e}")
        
        # Обработка текстовых сообщений
        def handle_text_message(chat_id, text, username, first_name):
            state = user_states.get(chat_id, {})
            action = state.get('action')
            
            # Отмена
            if text == t(chat_id, 'cancel'):
                user_states.pop(chat_id, None)
                user_sell_data.pop(chat_id, None)
                send_message(chat_id, t(chat_id, 'main_menu'), get_main_menu(chat_id))
                return
            
            # Заказ с телефоном
            if action == 'order_with_phone':
                car_id = state.get('car_id')
                if car_id and text:
                    complete_order(chat_id, car_id, text, username, first_name)
                    user_states.pop(chat_id, None)
                return
            
            # Продажа машины - пошаговый процесс
            if action == 'sell_car':
                step = state.get('step', 1)
                data = user_sell_data.get(chat_id, {})
                
                if step == 1:  # Марка
                    data['brand'] = text
                    user_sell_data[chat_id] = data
                    state['step'] = 2
                    send_message(chat_id, t(chat_id, 'sell_car_model'))
                
                elif step == 2:  # Модель
                    data['model'] = text
                    user_sell_data[chat_id] = data
                    state['step'] = 3
                    send_message(chat_id, t(chat_id, 'sell_car_year'))
                
                elif step == 3:  # Год
                    try:
                        year = int(text)
                        data['year'] = year
                        user_sell_data[chat_id] = data
                        state['step'] = 4
                        send_message(chat_id, t(chat_id, 'sell_car_mileage'))
                    except:
                        send_message(chat_id, "Пожалуйста, введите корректный год (например: 2020)")
                
                elif step == 4:  # Пробег
                    try:
                        mileage = int(text)
                        data['mileage'] = mileage
                        user_sell_data[chat_id] = data
                        state['step'] = 5
                        send_message(chat_id, t(chat_id, 'sell_car_price'))
                    except:
                        send_message(chat_id, "Пожалуйста, введите корректный пробег (например: 50000)")
                
                elif step == 5:  # Цена
                    try:
                        price = float(text)
                        data['price'] = price
                        user_sell_data[chat_id] = data
                        state['step'] = 6
                        send_message(chat_id, t(chat_id, 'sell_car_description'))
                    except:
                        send_message(chat_id, "Пожалуйста, введите корректную цену (например: 15000)")
                
                elif step == 6:  # Описание
                    data['description'] = text
                    user_sell_data[chat_id] = data
                    state['step'] = 7
                    send_message(chat_id, t(chat_id, 'sell_car_phone'))
                
                elif step == 7:  # Телефон
                    data['phone'] = text
                    user_sell_data[chat_id] = data
                    complete_sell_request(chat_id, username, first_name)
                
                user_states[chat_id] = state
                return
        
        # Основная обработка сообщений
        def handle_message(message):
            try:
                chat_id = message['chat']['id']
                text = message.get('text', '')
                username = message['chat'].get('username', '')
                first_name = message['chat'].get('first_name', '')
                
                # Проверяем, выбран ли язык
                if chat_id not in user_languages:
                    if text in ['🇷🇺 Русский', 'Русский', 'RU', 'ru']:
                        handle_language_selection(chat_id, 'ru')
                    elif text in ['🇺🇿 O\'zbek', 'O\'zbek', 'UZ', 'uz']:
                        handle_language_selection(chat_id, 'uz')
                    else:
                        handle_start(chat_id, username, first_name)
                    return
                
                # Обработка текстовых сообщений
                handle_text_message(chat_id, text, username, first_name)
                
                # Обработка команд после выбора языка
                if text == '/start':
                    handle_start(chat_id, username, first_name)
                
                elif text == '/help' or text == t(chat_id, 'help_btn'):
                    send_message(chat_id, t(chat_id, 'help'), get_main_menu(chat_id))
                
                elif text == t(chat_id, 'show_cars'):
                    show_cars(chat_id)
                
                elif text == t(chat_id, 'price_categories'):
                    show_categories(chat_id)
                
                elif text == t(chat_id, 'select_by_brand'):
                    show_brands(chat_id)
                
                elif text == t(chat_id, 'contact_manager'):
                    show_managers(chat_id)
                
                elif text == t(chat_id, 'sell_car'):
                    start_sell_car(chat_id)
                
                elif text.startswith('/'):
                    send_message(chat_id, t(chat_id, 'help'), get_main_menu(chat_id))
            
            except Exception as e:
                logger.error(f"❌ Ошибка обработки сообщения: {e}")
        
        logger.info("✅ Telegram бот запущен с выбором языка")
        
        # Основной цикл бота
        offset = 0
        while True:
            try:
                updates = get_updates(offset)
                
                if updates.get('ok'):
                    for update in updates.get('result', []):
                        offset = update['update_id'] + 1
                        
                        # Обработка callback_query
                        if 'callback_query' in update:
                            handle_callback_query(update['callback_query'])
                        
                        # Обработка обычных сообщений
                        elif 'message' in update:
                            handle_message(update['message'])
                
                time.sleep(1)
                
            except Exception as e:
                logger.error(f"❌ Ошибка в цикле бота: {e}")
                time.sleep(5)
    
    except Exception as e:
        logger.error(f"❌ Критическая ошибка Telegram бота: {e}")
        time.sleep(30)
        telegram_bot_simple()

# Запуск бота в отдельном потоке
def start_bot():
    try:
        bot_thread = threading.Thread(target=telegram_bot_simple, daemon=True)
        bot_thread.start()
        logger.info("🤖 Telegram бот запущен в фоне")
    except Exception as e:
        logger.error(f"❌ Не удалось запустить бот: {e}")

# Запускаем бота
start_bot()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    logger.info(f"🚀 Запуск Suvtekin Auto на порту {port}")
    logger.info(f"🌐 Сайт: http://localhost:{port}")
    logger.info(f"🔗 Админка: http://localhost:{port}/admin")
    logger.info(f"🔑 Логин: muha, Пароль: muhamed")
    logger.info(f"🤖 Telegram бот: @suvtekinn_bot")
    app.run(host='0.0.0.0', port=port, debug=False)
