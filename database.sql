CREATE DATABASE Fashionstore;

DROP TABLE IF EXISTS orders   CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS users    CASCADE;

CREATE TABLE users (
    user_id       SERIAL PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(100) NOT NULL UNIQUE,
    role          VARCHAR(20)  NOT NULL DEFAULT 'client',
    password_hash VARCHAR(200) NOT NULL DEFAULT ''
);

CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    name       VARCHAR(200)  NOT NULL,
    category   VARCHAR(50)  NOT NULL,
    price      DECIMAL(10,2) NOT NULL,
    size       VARCHAR(10)  NOT NULL,
    color      VARCHAR(50)  NOT NULL,
    quantity   INTEGER      NOT NULL DEFAULT 0
);

CREATE TABLE orders (
    order_id        SERIAL PRIMARY KEY,
    user_id         INTEGER      NOT NULL,
    product_id      INTEGER      NOT NULL,
    quantity        INTEGER      NOT NULL,
    payment_amount  DECIMAL(10,2) NOT NULL DEFAULT 0,
    payment_status  VARCHAR(20)  NOT NULL DEFAULT 'при получении',
    delivery_method VARCHAR(20)  NOT NULL DEFAULT 'самовывоз',
    order_date      TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    status          VARCHAR(30)  DEFAULT 'Новый',
    FOREIGN KEY (user_id)    REFERENCES users(user_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

INSERT INTO users (name, email, role, password_hash) VALUES
('Иван Петров',    'ivan@mail.ru',  'client',  ''),
('Мария Сидорова', 'maria@mail.ru', 'client',  ''),
('Алексей Козлов', 'alex@mail.ru',  'admin',   ''),
('Ольга Смирнова', 'olga@mail.ru',  'manager', ''),
('Дмитрий Волков', 'dima@mail.ru',  'client',  '');

INSERT INTO products (name, category, price, size, color, quantity) VALUES
('Платье летнее',        'Платья',          2990.00, 'M',  'Красный',    15),
('Платье вечернее',      'Платья',          5490.00, 'S',  'Чёрный',      8),
('Джинсы классические',  'Брюки',           3490.00, 'L',  'Синий',      20),
('Брюки чинос',          'Брюки',           2790.00, 'M',  'Бежевый',    12),
('Куртка демисезонная',  'Верхняя одежда',  6990.00, 'L',  'Зелёный',    10),
('Пальто шерстяное',     'Верхняя одежда',  9990.00, 'M',  'Серый',       5),
('Футболка базовая',     'Футболки',         990.00, 'S',  'Белый',      50),
('Футболка с принтом',   'Футболки',        1290.00, 'M',  'Чёрный',     30),
('Кроссовки спортивные', 'Обувь',           4990.00, '42', 'Белый',      18),
('Ботинки осенние',      'Обувь',           5990.00, '41', 'Коричневый',  7);

INSERT INTO orders (user_id, product_id, quantity, payment_amount,
                    payment_status, delivery_method, status) VALUES
(1, 1, 1,  3290.00, 'оплачен',       'курьер',    'Доставлен'),
(1, 7, 2,  1980.00, 'при получении', 'самовывоз', 'Доставлен'),
(2, 3, 1,  3790.00, 'оплачен',       'курьер',    'В обработке'),
(5, 9, 1,  4990.00, 'при получении', 'самовывоз', 'Новый'),
(2, 6, 1, 10290.00, 'при получении', 'курьер',    'Новый');


--Запрос 1. Товары дешевле 3000 руб.
SELECT name, category, price, size, color
FROM products
WHERE price < 3000
ORDER BY price ASC;

-- Запрос 2. Заказы с именами клиентов и данными об оплате
SELECT o.order_id, u.name AS client, p.name AS product,
       o.quantity, o.payment_amount, o.payment_status,
       o.delivery_method, o.status, o.order_date
FROM orders o
JOIN users    u ON o.user_id    = u.user_id
JOIN products p ON o.product_id = p.product_id
ORDER BY o.order_date DESC;

-- Запрос 3. Количество товаров и остатков по категориям
SELECT category, COUNT(*) AS total_products, SUM(quantity) AS total_stock
FROM products
GROUP BY category
ORDER BY total_stock DESC;

-- Запрос 4. Товары с малым остатком на складе
SELECT name, category, size, color, quantity
FROM products
WHERE quantity < 10
ORDER BY quantity ASC;

-- Запрос 5. Заказы конкретного клиента
SELECT o.order_id, p.name AS product, o.quantity,
       o.payment_amount, o.payment_status, o.status
FROM orders o
JOIN products p ON o.product_id = p.product_id
WHERE o.user_id = 1
ORDER BY o.order_date DESC;

-- Запрос 6. Заказы с оплатой «при получении»
SELECT o.order_id, u.name AS client, p.name AS product,
       o.payment_amount, o.delivery_method
FROM orders o
JOIN users    u ON o.user_id    = u.user_id
JOIN products p ON o.product_id = p.product_id
WHERE o.payment_status = 'при получении'
ORDER BY o.order_date DESC;

-- Запрос 7. Выручка по способам доставки
SELECT delivery_method,
       COUNT(*)              AS total_orders,
       SUM(payment_amount)   AS total_revenue
FROM orders
GROUP BY delivery_method
ORDER BY total_revenue DESC;