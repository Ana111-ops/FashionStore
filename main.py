import os
import hashlib
import secrets
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="FashionStore — Интернет-магазин одежды")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SECRET_KEY", "change-me-secret-key"))

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

DB_CONFIG = {
    "dbname":   os.getenv("DB_NAME", "fashionstore"),
    "user":     os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD"),
    "host":     os.getenv("DB_HOST", "127.0.0.1"),
    "port":     os.getenv("DB_PORT", "5432"),
}

DELIVERY_COST = {"курьер": 300, "самовывоз": 0}

ROLE_NAMES = {"client": "Клиент", "manager": "Менеджер", "admin": "Администратор"}

DEFAULT_PASSWORDS = {"client": "123456", "manager": "mgr1", "admin": "admin1"}

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${h}"

def check_password(password: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$")
    except (ValueError, AttributeError):
        return False
    return hashlib.pbkdf2_hmac("sha256", password.encode(),
                               salt.encode(), 100_000).hex() == h

def get_db():
    return psycopg2.connect(**DB_CONFIG)

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id       SERIAL PRIMARY KEY,
            name          VARCHAR(100) NOT NULL,
            email         VARCHAR(100) NOT NULL UNIQUE,
            role          VARCHAR(20)  DEFAULT 'client',
            password_hash VARCHAR(200) NOT NULL DEFAULT ''
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            product_id SERIAL PRIMARY KEY,
            name       VARCHAR(200) NOT NULL,
            category   VARCHAR(50)  NOT NULL,
            price      DECIMAL(10,2) NOT NULL,
            size       VARCHAR(10)  NOT NULL,
            color      VARCHAR(50)  NOT NULL,
            quantity   INTEGER      NOT NULL DEFAULT 0
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id        SERIAL PRIMARY KEY,
            user_id         INTEGER NOT NULL,
            product_id      INTEGER NOT NULL,
            quantity        INTEGER NOT NULL,
            payment_amount  DECIMAL(10,2) NOT NULL DEFAULT 0,
            payment_status  VARCHAR(20) DEFAULT 'при получении',
            delivery_method VARCHAR(20) DEFAULT 'самовывоз',
            order_date      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status          VARCHAR(30) DEFAULT 'Новый',
            FOREIGN KEY (user_id)    REFERENCES users(user_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
    """)

    cur.execute("""
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'users' AND column_name = 'password_hash'
    """)
    if cur.fetchone() is None:
        cur.execute("ALTER TABLE users ADD COLUMN password_hash VARCHAR(200) DEFAULT ''")

    cur.execute("SELECT user_id, role FROM users WHERE password_hash IS NULL OR password_hash = ''")
    for row in cur.fetchall():
        cur.execute("UPDATE users SET password_hash = %s WHERE user_id = %s",
                    (hash_password(DEFAULT_PASSWORDS.get(row[1], "123456")), row[0]))

    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        users = [
            ("Иван Петров",    "ivan@mail.ru",  "client",  hash_password("123456")),
            ("Мария Сидорова", "maria@mail.ru", "client",  hash_password("123456")),
            ("Алексей Козлов", "alex@mail.ru",  "admin",   hash_password("admin1")),
            ("Ольга Смирнова", "olga@mail.ru",  "manager", hash_password("mgr1")),
            ("Дмитрий Волков", "dima@mail.ru",  "client",  hash_password("123456")),
        ]
        cur.executemany(
            "INSERT INTO users (name, email, role, password_hash) VALUES (%s,%s,%s,%s)", users)

        products = [
            ("Платье летнее",       "Платья",          2990.00, "M",  "Красный",   15),
            ("Платье вечернее",     "Платья",          5490.00, "S",  "Чёрный",     8),
            ("Джинсы классические", "Брюки",           3490.00, "L",  "Синий",     20),
            ("Брюки чинос",         "Брюки",           2790.00, "M",  "Бежевый",   12),
            ("Куртка демисезонная", "Верхняя одежда",  6990.00, "L",  "Зелёный",   10),
            ("Пальто шерстяное",    "Верхняя одежда",  9990.00, "M",  "Серый",      5),
            ("Футболка базовая",    "Футболки",         990.00, "S",  "Белый",     50),
            ("Футболка с принтом",  "Футболки",        1290.00, "M",  "Чёрный",    30),
            ("Кроссовки спортивные","Обувь",           4990.00, "42", "Белый",     18),
            ("Ботинки осенние",     "Обувь",           5990.00, "41", "Коричневый", 7),
        ]
        cur.executemany(
            "INSERT INTO products (name, category, price, size, color, quantity) "
            "VALUES (%s,%s,%s,%s,%s,%s)", products)

        orders = [
            (1, 1, 1, 3290.00,  'оплачен',       'курьер',    'Доставлен'),
            (1, 7, 2, 1980.00,  'при получении', 'самовывоз', 'Доставлен'),
            (2, 3, 1, 3790.00,  'оплачен',       'курьер',    'В обработке'),
            (5, 9, 1, 4990.00,  'при получении', 'самовывоз', 'Новый'),
            (2, 6, 1, 10290.00, 'при получении', 'курьер',    'Новый'),
        ]
        cur.executemany(
            "INSERT INTO orders (user_id, product_id, quantity, payment_amount, "
            "payment_status, delivery_method, status) VALUES (%s,%s,%s,%s,%s,%s,%s)", orders)

    conn.commit()
    conn.close()
    print("Таблицы созданы / тестовые данные загружены.")

def get_current_user(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT user_id, name, email, role FROM users WHERE user_id = %s", (user_id,))
    user = cur.fetchone()
    conn.close()
    return user

def render(template: str, request: Request, **context):
    context["user"] = get_current_user(request)
    context["role_names"] = ROLE_NAMES
    return templates.TemplateResponse(request, template, context)

def check_access(request: Request, allowed_roles: list):
    user = get_current_user(request)
    if user is None:
        return None, RedirectResponse(url="/login", status_code=303)
    if user["role"] not in allowed_roles:
        return user, HTMLResponse(content="403 — Доступ запрещён: недостаточно прав", status_code=403)
    return user, None

@app.get("/", response_class=HTMLResponse)
def index(request: Request, search: str = ""):
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    if search:
        cur.execute("""
            SELECT * FROM products
            WHERE LOWER(name) LIKE LOWER(%s) OR LOWER(category) LIKE LOWER(%s)
            ORDER BY price ASC
        """, (f"%{search}%", f"%{search}%"))
    else:
        cur.execute("SELECT * FROM products ORDER BY category, name")
    products = cur.fetchall()
    conn.close()
    return render("index.html", request, products=products, search=search)

@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    if get_current_user(request):
        return RedirectResponse(url="/", status_code=303)
    return render("login.html", request, error=None)

@app.post("/login")
def login_submit(request: Request, email: str = Form(...), password: str = Form(...)):
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM users WHERE email = %s", (email.strip().lower(),))
    user = cur.fetchone()
    conn.close()

    if user is None or not check_password(password, user["password_hash"]):
        return render("login.html", request, error="Неверный email или пароль.")

    request.session["user_id"] = user["user_id"]
    return RedirectResponse(url="/", status_code=303)

@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)

@app.get("/order/{product_id}", response_class=HTMLResponse)
def order_form(request: Request, product_id: int, error: str = ""):
    user, err = check_access(request, ["client"])
    if err:
        return err

    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM products WHERE product_id = %s", (product_id,))
    product = cur.fetchone()
    conn.close()

    if product is None:
        return HTMLResponse(content="Товар не найден", status_code=404)

    error_msg = None
    if error == "quantity":
        error_msg = "Ошибка: товара недостаточно на складе или введено неверное количество."

    return render("order.html", request, product=product, error=error_msg)

@app.post("/order/{product_id}")
def order_submit(request: Request, product_id: int,
                 quantity: int = Form(...),
                 delivery_method: str = Form(...),
                 payment_status: str = Form(...)):
    user, err = check_access(request, ["client"])
    if err:
        return err

    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute("SELECT * FROM products WHERE product_id = %s", (product_id,))
    product = cur.fetchone()
    if product is None:
        conn.close()
        return RedirectResponse(url="/", status_code=303)

    if quantity <= 0 or product["quantity"] < quantity:
        conn.close()
        return RedirectResponse(url=f"/order/{product_id}?error=quantity", status_code=303)

    if delivery_method not in DELIVERY_COST:
        delivery_method = "самовывоз"
    if payment_status not in ["при получении", "оплачен"]:
        payment_status = "при получении"

    payment_amount = float(product["price"]) * quantity + DELIVERY_COST[delivery_method]

    cur.execute(
        "INSERT INTO orders (user_id, product_id, quantity, payment_amount, "
        "payment_status, delivery_method) VALUES (%s,%s,%s,%s,%s,%s)",
        (user["user_id"], product_id, quantity, payment_amount, payment_status, delivery_method)
    )
    cur.execute("UPDATE products SET quantity = quantity - %s WHERE product_id = %s",
                (quantity, product_id))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/my-orders", status_code=303)

@app.get("/my-orders", response_class=HTMLResponse)
def my_orders(request: Request):
    user, err = check_access(request, ["client"])
    if err:
        return err

    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT o.order_id, p.name AS product, o.quantity, o.payment_amount,
               o.payment_status, o.delivery_method, o.status, o.order_date
        FROM orders o
        JOIN products p ON o.product_id = p.product_id
        WHERE o.user_id = %s
        ORDER BY o.order_date DESC
    """, (user["user_id"],))
    orders = cur.fetchall()
    conn.close()

    return render("my_orders.html", request, orders=orders)

@app.get("/orders", response_class=HTMLResponse)
def orders(request: Request):
    user, err = check_access(request, ["manager", "admin"])
    if err:
        return err

    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT o.order_id, u.name AS client, p.name AS product,
               o.quantity, o.payment_amount, o.payment_status,
               o.delivery_method, o.status, o.order_date
        FROM orders o
        JOIN users    u ON o.user_id    = u.user_id
        JOIN products p ON o.product_id = p.product_id
        ORDER BY o.order_date DESC
    """)
    all_orders = cur.fetchall()
    conn.close()
    return render("orders.html", request, orders=all_orders)

@app.post("/orders/{order_id}/status")
def change_status(request: Request, order_id: int, status: str = Form(...)):
    user, err = check_access(request, ["manager", "admin"])
    if err:
        return err

    if status in ["Новый", "В обработке", "Доставлен", "Отменён"]:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("UPDATE orders SET status = %s WHERE order_id = %s", (status, order_id))
        conn.commit()
        conn.close()
    return RedirectResponse(url="/orders", status_code=303)

@app.get("/admin/add", response_class=HTMLResponse)
def admin_add_form(request: Request, error: str = ""):
    user, err = check_access(request, ["admin"])
    if err:
        return err
    error_msg = "Ошибка: заполните все поля, цена > 0, количество ≥ 0." if error == "invalid" else None
    return render("admin_add.html", request, error=error_msg)

@app.post("/admin/add")
def admin_add_submit(request: Request,
                     name: str = Form(...), category: str = Form(...),
                     price: float = Form(...), size: str = Form(...),
                     color: str = Form(...), quantity: int = Form(...)):
    user, err = check_access(request, ["admin"])
    if err:
        return err

    if (not name.strip() or not category.strip() or not size.strip()
            or not color.strip() or price <= 0 or quantity < 0):
        return RedirectResponse(url="/admin/add?error=invalid", status_code=303)

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO products (name, category, price, size, color, quantity) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (name.strip(), category.strip(), price, size.strip(), color.strip(), quantity))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/", status_code=303)

@app.on_event("startup")
def startup():
    init_db()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)