-- Idempotent migration: add multi-workspace isolation and audit_events table.
-- Safe to run on an existing CreamOS database (e.g. Neon production).

CREATE TABLE IF NOT EXISTS workspaces (
    workspace_id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    slug VARCHAR(120) UNIQUE NOT NULL,
    is_demo_sandbox BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO workspaces (workspace_id, name, slug, is_demo_sandbox)
VALUES (1, 'CreamXEmirates', 'creamxemirates', FALSE)
ON CONFLICT (slug) DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('workspaces', 'workspace_id'),
    COALESCE((SELECT MAX(workspace_id) FROM workspaces), 1)
);

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS workspace_id INTEGER NOT NULL DEFAULT 1
        REFERENCES workspaces(workspace_id) ON DELETE CASCADE;

ALTER TABLE products
    ADD COLUMN IF NOT EXISTS workspace_id INTEGER NOT NULL DEFAULT 1
        REFERENCES workspaces(workspace_id) ON DELETE CASCADE;

ALTER TABLE customers
    ADD COLUMN IF NOT EXISTS workspace_id INTEGER NOT NULL DEFAULT 1
        REFERENCES workspaces(workspace_id) ON DELETE CASCADE;

ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS workspace_id INTEGER NOT NULL DEFAULT 1
        REFERENCES workspaces(workspace_id) ON DELETE CASCADE;

ALTER TABLE expenses
    ADD COLUMN IF NOT EXISTS workspace_id INTEGER NOT NULL DEFAULT 1
        REFERENCES workspaces(workspace_id) ON DELETE CASCADE;

-- Ensure ON DELETE CASCADE on order_items.order_id and payments.order_id so
-- expired demo sandboxes can be cleanly purged by deleting their workspace.
DO $$
DECLARE
    fk_name TEXT;
BEGIN
    SELECT conname INTO fk_name
    FROM pg_constraint
    WHERE conrelid = 'order_items'::regclass
      AND confrelid = 'orders'::regclass
      AND contype = 'f'
      AND confdeltype <> 'c'
    LIMIT 1;
    IF fk_name IS NOT NULL THEN
        EXECUTE format('ALTER TABLE order_items DROP CONSTRAINT %I', fk_name);
        ALTER TABLE order_items
            ADD CONSTRAINT order_items_order_id_fkey
            FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE;
    END IF;

    SELECT conname INTO fk_name
    FROM pg_constraint
    WHERE conrelid = 'payments'::regclass
      AND confrelid = 'orders'::regclass
      AND contype = 'f'
      AND confdeltype <> 'c'
    LIMIT 1;
    IF fk_name IS NOT NULL THEN
        EXECUTE format('ALTER TABLE payments DROP CONSTRAINT %I', fk_name);
        ALTER TABLE payments
            ADD CONSTRAINT payments_order_id_fkey
            FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE;
    END IF;
END $$;

-- Protect canonical showcase dataset: public demo account is read-only;
-- visitors who want to test mutations use POST /auth/demo-sandbox.
UPDATE users
SET role = 'analyst'
WHERE email = 'demo@creamos.io' AND workspace_id = 1;

CREATE TABLE IF NOT EXISTS audit_events (
    event_id SERIAL PRIMARY KEY,
    workspace_id INTEGER NOT NULL REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
    actor_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    entity_type VARCHAR(40) NOT NULL,
    entity_id INTEGER NOT NULL,
    action VARCHAR(60) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_workspace_id ON users (workspace_id);
CREATE INDEX IF NOT EXISTS idx_products_workspace_id ON products (workspace_id);
CREATE INDEX IF NOT EXISTS idx_customers_workspace_id ON customers (workspace_id);
CREATE INDEX IF NOT EXISTS idx_orders_workspace_id ON orders (workspace_id);
CREATE INDEX IF NOT EXISTS idx_expenses_workspace_id ON expenses (workspace_id);
CREATE INDEX IF NOT EXISTS idx_audit_events_workspace_id ON audit_events (workspace_id, created_at DESC);
