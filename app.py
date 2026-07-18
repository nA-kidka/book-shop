from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from datetime import datetime, timedelta
from models import db, User, Book, Rental
from apscheduler.schedulers.background import BackgroundScheduler
import atexit

app = Flask(__name__)
app.config['SECRET_KEY'] = 'bookshop-secret-key-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bookshop.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def seed_data():
    if Book.query.count() == 0:
        books = [
            Book(title='Мастер и Маргарита', author='Михаил Булгаков', category='Роман', year=1967, price=500, description='Знаменитый роман о дьяволе, посетившем Москву'),
            Book(title='Преступление и наказание', author='Фёдор Достоевский', category='Роман', year=1866, price=450, description='Философский роман о морали и искуплении'),
            Book(title='Война и мир', author='Лев Толстой', category='Роман', year=1869, price=600, description='Эпопея о жизни русского общества в эпоху Наполеоновских войн'),
            Book(title='1984', author='Джордж Оруэлл', category='Антиутопия', year=1949, price=400, description='Роман-антиутопия о тоталитарном обществе'),
            Book(title='Убить пересмешника', author='Харпер Ли', category='Роман', year=1960, price=350, description='Роман о расовой несправедливости на Юге США'),
            Book(title='Сто лет одиночества', author='Габриэль Гарсиа Маркес', category='Магический реализм', year=1967, price=550, description='Семейная сага о семье Буэндиа'),
            Book(title='Гарри Поттер и философский камень', author='Дж.К. Роулинг', category='Фэнтези', year=1997, price=700, description='Первая книга о юном волшебнике'),
            Book(title='Дюна', author='Фрэнк Герберт', category='Фантастика', year=1965, price=650, description='Эпическая научно-фантастическая сага'),
            Book(title='Маленький принц', author='Антуан де Сент-Экзюпери', category='Сказка', year=1943, price=300, description='Философская сказка о дружбе и любви'),
            Book(title='Анна Каренина', author='Лев Толстой', category='Роман', year=1877, price=480, description='Трагическая история любви'),
            Book(title='Три товарища', author='Эрих Мария Ремарк', category='Роман', year=1936, price=420, description='Роман о дружбе и любви после Первой мировой'),
            Book(title='Над пропастью во ржи', author='Джером Сэлинджер', category='Роман', year=1951, price=380, description='Роман о подростковом бунте'),
        ]
        db.session.add_all(books)

        if User.query.filter_by(username='admin').first() is None:
            admin = User(username='admin', email='admin@bookshop.com', password=bcrypt.generate_password_hash('admin123').decode('utf-8'), role='admin')
            db.session.add(admin)

        if User.query.filter_by(username='user').first() is None:
            user = User(username='user', email='user@bookshop.com', password=bcrypt.generate_password_hash('user123').decode('utf-8'), role='user')
            db.session.add(user)

        db.session.commit()

def check_expired_rentals():
    with app.app_context():
        now = datetime.utcnow()
        expired = Rental.query.filter(Rental.end_date < now, Rental.status == 'active').all()
        for rental in expired:
            rental.status = 'expired'
            rental.book.is_available = True
            rental.book.status = 'available'
        db.session.commit()

        ending_soon = Rental.query.filter(
            Rental.end_date <= now + timedelta(days=2),
            Rental.end_date > now,
            Rental.status == 'active',
            Rental.notified == False
        ).all()
        for rental in ending_soon:
            rental.notified = True
            flash(f'Напоминание: срок аренды книги "{rental.book.title}" истекает {rental.end_date.strftime("%d.%m.%Y")}', 'warning')
        db.session.commit()

scheduler = BackgroundScheduler()
scheduler.add_job(func=check_expired_rentals, trigger="interval", hours=1)
scheduler.start()
atexit.register(lambda: scheduler.shutdown())

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        existing = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing:
            flash('Пользователь с таким именем или email уже существует', 'danger')
            return redirect(url_for('register'))
        hashed = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(username=username, email=email, password=hashed, role='user')
        db.session.add(user)
        db.session.commit()
        flash('Регистрация успешна! Войдите в систему.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('user_dashboard'))
        flash('Неверное имя пользователя или пароль', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/user/dashboard')
@login_required
def user_dashboard():
    if current_user.role != 'user':
        return redirect(url_for('admin_dashboard'))
    active_rentals = Rental.query.filter_by(user_id=current_user.id, status='active').count()
    return render_template('user/dashboard.html', active_rentals=active_rentals)

@app.route('/user/books')
@login_required
def user_books():
    category = request.args.get('category', '')
    author = request.args.get('author', '')
    year = request.args.get('year', '')
    query = Book.query.filter_by(is_available=True)
    if category:
        query = query.filter_by(category=category)
    if author:
        query = query.filter(Book.author.ilike(f'%{author}%'))
    if year:
        query = query.filter_by(year=int(year))
    books = query.all()
    categories = db.session.query(Book.category).distinct().all()
    authors = db.session.query(Book.author).distinct().all()
    years = db.session.query(Book.year).distinct().order_by(Book.year).all()
    return render_template('user/books.html', books=books, categories=[c[0] for c in categories], authors=[a[0] for a in authors], years=[y[0] for y in years])

@app.route('/user/rent/<int:book_id>', methods=['GET', 'POST'])
@login_required
def rent_book(book_id):
    book = Book.query.get_or_404(book_id)
    if not book.is_available:
        flash('Книга недоступна для аренды', 'danger')
        return redirect(url_for('user_books'))
    if request.method == 'POST':
        rental_type = request.form['rental_type']
        days = {'2weeks': 14, '1month': 30, '3months': 90}
        end_date = datetime.utcnow() + timedelta(days=days[rental_type])
        rental = Rental(user_id=current_user.id, book_id=book.id, rental_type=rental_type, start_date=datetime.utcnow(), end_date=end_date, status='active')
        book.is_available = False
        book.status = 'rented'
        db.session.add(rental)
        db.session.commit()
        flash(f'Книга "{book.title}" успешно арендована до {end_date.strftime("%d.%m.%Y")}', 'success')
        return redirect(url_for('my_rentals'))
    return render_template('user/rent.html', book=book)

@app.route('/user/rentals')
@login_required
def my_rentals():
    rentals = Rental.query.filter_by(user_id=current_user.id).order_by(Rental.start_date.desc()).all()
    return render_template('user/rentals.html', rentals=rentals)

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    total_books = Book.query.count()
    total_users = User.query.count()
    active_rentals = Rental.query.filter_by(status='active').count()
    expired_rentals = Rental.query.filter_by(status='expired').count()
    return render_template('admin/dashboard.html', total_books=total_books, total_users=total_users, active_rentals=active_rentals, expired_rentals=expired_rentals)

@app.route('/admin/books')
@login_required
def admin_books():
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    books = Book.query.all()
    return render_template('admin/books.html', books=books)

@app.route('/admin/books/add', methods=['GET', 'POST'])
@login_required
def add_book():
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    if request.method == 'POST':
        book = Book(
            title=request.form['title'],
            author=request.form['author'],
            category=request.form['category'],
            year=int(request.form['year']),
            price=float(request.form['price']),
            description=request.form['description'],
            is_available=True,
            status='available'
        )
        db.session.add(book)
        db.session.commit()
        flash('Книга добавлена', 'success')
        return redirect(url_for('admin_books'))
    return render_template('admin/book_form.html')

@app.route('/admin/books/edit/<int:book_id>', methods=['GET', 'POST'])
@login_required
def edit_book(book_id):
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    book = Book.query.get_or_404(book_id)
    if request.method == 'POST':
        book.title = request.form['title']
        book.author = request.form['author']
        book.category = request.form['category']
        book.year = int(request.form['year'])
        book.price = float(request.form['price'])
        book.description = request.form['description']
        book.is_available = 'is_available' in request.form
        book.status = 'available' if book.is_available else 'rented'
        db.session.commit()
        flash('Книга обновлена', 'success')
        return redirect(url_for('admin_books'))
    return render_template('admin/book_form.html', book=book)

@app.route('/admin/books/delete/<int:book_id>')
@login_required
def delete_book(book_id):
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    book = Book.query.get_or_404(book_id)
    Rental.query.filter_by(book_id=book.id).delete()
    db.session.delete(book)
    db.session.commit()
    flash('Книга удалена', 'success')
    return redirect(url_for('admin_books'))

@app.route('/admin/rentals')
@login_required
def admin_rentals():
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    rentals = Rental.query.order_by(Rental.start_date.desc()).all()
    return render_template('admin/rentals.html', rentals=rentals)

@app.route('/admin/rentals/return/<int:rental_id>')
@login_required
def return_book(rental_id):
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    rental = Rental.query.get_or_404(rental_id)
    rental.status = 'returned'
    rental.book.is_available = True
    rental.book.status = 'available'
    db.session.commit()
    flash('Книга возвращена', 'success')
    return redirect(url_for('admin_rentals'))

@app.route('/admin/remind/<int:rental_id>')
@login_required
def remind_user(rental_id):
    if current_user.role != 'admin':
        return redirect(url_for('user_dashboard'))
    rental = Rental.query.get_or_404(rental_id)
    flash(f'Напоминание отправлено пользователю {rental.user.username}: срок аренды книги "{rental.book.title}" истекает {rental.end_date.strftime("%d.%m.%Y")}', 'info')
    rental.notified = True
    db.session.commit()
    return redirect(url_for('admin_rentals'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_data()
    app.run(debug=True, port=3000)
