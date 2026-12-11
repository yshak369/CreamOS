-- Idempotent seed data for CreamOS (CreamXEmirates canonical showcase workspace)

INSERT INTO workspaces (workspace_id, name, slug, is_demo_sandbox)
VALUES (1, 'CreamXEmirates', 'creamxemirates', FALSE)
ON CONFLICT (slug) DO NOTHING;

-- Public demo viewer is read-only ('analyst') so showcase numbers stay pristine.
-- Interactive edits run in isolated ephemeral workspaces via POST /auth/demo-sandbox.
INSERT INTO users (workspace_id, name, email, password_hash, role)
VALUES (
    1,
    'CreamOS Showcase Viewer',
    'demo@creamos.io',
    '$2b$12$p9HPn/Z0Jv5shltuMSyYhOm7TIRX5FAFnsFE5dU/S2PmfWwk8XAD6',
    'analyst'
)
ON CONFLICT (email) DO NOTHING;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM products) THEN
        INSERT INTO products (product_id, name, selling_price, cost_price) VALUES
            (1, 'Saffron Glow Night Cream (50g)', 1299.00, 460.00),
            (2, 'Oud & Rose Hydra Serum (30ml)', 1499.00, 540.00),
            (3, '24K Radiance Day Moisturizer', 999.00, 380.00),
            (4, 'Royal Dates & Honey Lip Elixir', 499.00, 165.00),
            (5, 'Emirates Bridal Glow Bundle', 2499.00, 890.00);

        INSERT INTO customers (customer_id, name, phone, address, pincode) VALUES
            (1, 'Aisha Khan', '+919820112233', 'Bandra West, Mumbai', '400050'),
            (2, 'Rohan Mehta', '+919811445566', 'Indiranagar, Bengaluru', '560038'),
            (3, 'Zoya Siddiqui', '+919870998877', 'Jubilee Hills, Hyderabad', '500033'),
            (4, 'Kabir Sharma', '+919818223344', 'South Extension, New Delhi', '110049'),
            (5, 'Neha Kapoor', '+919822667788', 'Koregaon Park, Pune', '411001'),
            (6, 'Arjun Nair', '+919845334455', 'Panampilly Nagar, Kochi', '682036');

        INSERT INTO orders (order_id, customer_id, order_date, source, payment_method, payment_status, order_status, shipping_cost) VALUES
            (1,  1, '2026-07-08 11:20:00', 'Shopify',   'UPI',         'Paid',     'Delivered', 60.00),
            (2,  2, '2026-07-19 15:45:00', 'Instagram', 'Card',        'Paid',     'Delivered', 65.00),
            (3,  3, '2026-08-05 10:10:00', 'Shopify',   'UPI',         'Paid',     'Delivered', 55.00),
            (4,  1, '2026-08-21 18:30:00', 'WhatsApp',  'UPI',         'Paid',     'Delivered', 50.00),
            (5,  4, '2026-09-04 12:15:00', 'Amazon',    'Card',        'Paid',     'Delivered', 75.00),
            (6,  2, '2026-09-17 14:05:00', 'Shopify',   'NetBanking',  'Paid',     'Delivered', 60.00),
            (7,  5, '2026-09-26 19:40:00', 'Instagram', 'UPI',         'Paid',     'Delivered', 55.00),
            (8,  6, '2026-10-03 09:50:00', 'Shopify',   'COD',         'Paid',     'Delivered', 80.00),
            (9,  1, '2026-10-14 16:20:00', 'Shopify',   'Card',        'Paid',     'Delivered', 60.00),
            (10, 3, '2026-10-25 13:10:00', 'Instagram', 'UPI',         'Paid',     'Delivered', 55.00),
            (11, 4, '2026-11-06 11:45:00', 'Amazon',    'Card',        'Paid',     'Delivered', 75.00),
            (12, 5, '2026-11-18 17:00:00', 'WhatsApp',  'UPI',         'Paid',     'Delivered', 50.00),
            (13, 2, '2026-11-27 20:15:00', 'Shopify',   'UPI',         'Paid',     'Delivered', 60.00),
            (14, 6, '2026-12-01 10:30:00', 'Instagram', 'UPI',         'Paid',     'Shipped',   55.00),
            (15, 1, '2026-12-04 14:55:00', 'Shopify',   'Card',        'Paid',     'Confirmed', 60.00),
            (16, 4, '2026-12-05 16:40:00', 'Amazon',    'COD',         'Pending',  'Cancelled', 0.00),
            (17, 5, '2026-11-22 13:20:00', 'Instagram', 'COD',         'Pending',  'RTO',       75.00),
            (18, 6, '2026-12-06 18:10:00', 'WhatsApp',  'COD',         'Pending',  'Returned',  80.00);

        INSERT INTO order_items (order_id, product_id, quantity, unit_price, unit_cost, discount_amount) VALUES
            (1,  1, 2, 1299.00, 460.00, 100.00),
            (2,  2, 1, 1499.00, 540.00, 0.00),
            (3,  5, 1, 2499.00, 890.00, 200.00),
            (4,  3, 2, 999.00,  380.00, 0.00),
            (5,  1, 1, 1299.00, 460.00, 0.00),
            (5,  4, 2, 499.00,  165.00, 50.00),
            (6,  5, 1, 2499.00, 890.00, 150.00),
            (7,  2, 2, 1499.00, 540.00, 200.00),
            (8,  3, 1, 999.00,  380.00, 0.00),
            (9,  5, 2, 2499.00, 890.00, 300.00),
            (10, 1, 2, 1299.00, 460.00, 100.00),
            (11, 2, 1, 1499.00, 540.00, 0.00),
            (11, 3, 1, 999.00,  380.00, 100.00),
            (12, 4, 3, 499.00,  165.00, 97.00),
            (13, 5, 1, 2499.00, 890.00, 0.00),
            (14, 1, 2, 1299.00, 460.00, 100.00),
            (15, 5, 1, 2499.00, 890.00, 0.00),
            (15, 4, 1, 499.00,  165.00, 0.00),
            (16, 3, 1, 999.00,  380.00, 0.00),
            (17, 2, 1, 1499.00, 540.00, 0.00),
            (18, 1, 1, 1299.00, 460.00, 0.00);

        INSERT INTO payments (order_id, amount, payment_method, payment_status, gateway, transaction_id, gateway_fee) VALUES
            (1,  2498.00, 'UPI',        'Paid',    'Razorpay', 'rzp_demo_0001', 49.96),
            (2,  1499.00, 'Card',       'Paid',    'Razorpay', 'rzp_demo_0002', 35.98),
            (3,  2299.00, 'UPI',        'Paid',    'Razorpay', 'rzp_demo_0003', 45.98),
            (4,  1998.00, 'UPI',        'Paid',    'Cashfree', 'cf_demo_0004',  39.96),
            (5,  2247.00, 'Card',       'Paid',    'AmazonPay','amz_demo_0005', 56.18),
            (6,  2349.00, 'NetBanking', 'Paid',    'Razorpay', 'rzp_demo_0006', 46.98),
            (7,  2798.00, 'UPI',        'Paid',    'Razorpay', 'rzp_demo_0007', 55.96),
            (8,  999.00,  'COD',        'Paid',    'Shiprocket','cod_demo_0008', 35.00),
            (9,  4698.00, 'Card',       'Paid',    'Razorpay', 'rzp_demo_0009', 93.96),
            (10, 2498.00, 'UPI',        'Paid',    'Razorpay', 'rzp_demo_0010', 49.96),
            (11, 2398.00, 'Card',       'Paid',    'AmazonPay','amz_demo_0011', 59.95),
            (12, 1400.00, 'UPI',        'Paid',    'Cashfree', 'cf_demo_0012',  28.00),
            (13, 2499.00, 'UPI',        'Paid',    'Razorpay', 'rzp_demo_0013', 49.98),
            (14, 2498.00, 'UPI',        'Paid',    'Razorpay', 'rzp_demo_0014', 49.96),
            (15, 2998.00, 'Card',       'Paid',    'Razorpay', 'rzp_demo_0015', 59.96),
            (16, 999.00,  'COD',        'Pending', 'AmazonPay','amz_demo_0016', 0.00),
            (17, 1499.00, 'COD',        'Pending', 'Shiprocket','cod_demo_0017', 0.00),
            (18, 1299.00, 'COD',        'Pending', 'Shiprocket','cod_demo_0018', 0.00);

        INSERT INTO expenses (expense_date, category, amount, description) VALUES
            ('2026-07-15 10:00:00', 'Meta Ads',  950.00,  'July Instagram & FB awareness campaign'),
            ('2026-08-15 10:00:00', 'Meta Ads',  1100.00, 'August Independence Day skincare promo'),
            ('2026-09-15 10:00:00', 'Meta Ads',  1650.00, 'September retargeting + bundle ads'),
            ('2026-10-15 10:00:00', 'Meta Ads',  1850.00, 'October festive glow campaign'),
            ('2026-11-15 10:00:00', 'Meta Ads',  1400.00, 'November bridal & gifting campaign'),
            ('2026-12-03 10:00:00', 'Meta Ads',  1200.00, 'December winter hydration ads'),
            ('2026-11-20 12:00:00', 'Packaging', 650.00,  'Gold-foil gift boxes batch');

        PERFORM setval(pg_get_serial_sequence('products', 'product_id'), COALESCE((SELECT MAX(product_id) FROM products), 1));
        PERFORM setval(pg_get_serial_sequence('customers', 'customer_id'), COALESCE((SELECT MAX(customer_id) FROM customers), 1));
        PERFORM setval(pg_get_serial_sequence('orders', 'order_id'), COALESCE((SELECT MAX(order_id) FROM orders), 1));
        PERFORM setval(pg_get_serial_sequence('order_items', 'order_item_id'), COALESCE((SELECT MAX(order_item_id) FROM order_items), 1));
        PERFORM setval(pg_get_serial_sequence('payments', 'payment_id'), COALESCE((SELECT MAX(payment_id) FROM payments), 1));
        PERFORM setval(pg_get_serial_sequence('expenses', 'expense_id'), COALESCE((SELECT MAX(expense_id) FROM expenses), 1));
    END IF;
END $$;
