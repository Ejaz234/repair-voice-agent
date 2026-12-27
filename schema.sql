DROP TABLE IF EXISTS schedule, call_responses, waiting_list, visits, technicians, customers;
CREATE TABLE customers (id SERIAL PRIMARY KEY, name TEXT, phone TEXT, do_not_call BOOLEAN DEFAULT FALSE);
CREATE TABLE technicians (id SERIAL PRIMARY KEY, name TEXT);
CREATE TABLE visits (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, visit_date DATE, status TEXT DEFAULT 'booked');
CREATE TABLE waiting_list (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, preferred_slot TEXT);
CREATE TABLE call_responses (id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, response TEXT, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE schedule (
  id SERIAL PRIMARY KEY, customer_id INT REFERENCES customers, technician_id INT REFERENCES technicians,
  visit_date DATE, slot TEXT CHECK (slot IN ('10-12','12-2','2-4','4-6')), reason TEXT,
  UNIQUE (technician_id, visit_date, slot),   -- no double booking
  UNIQUE (customer_id, visit_date));

INSERT INTO customers (name, phone) SELECT 'Customer ' || g, '90000000' || lpad(g::text,2,'0') FROM generate_series(1,14) g;
INSERT INTO technicians (name) VALUES ('Ravi'), ('Amit'), ('Sunil');
INSERT INTO visits (customer_id, visit_date) SELECT g, CURRENT_DATE+1 FROM generate_series(1,10) g;
INSERT INTO waiting_list (customer_id, preferred_slot) VALUES (11,'10-12'),(12,'2-4'),(13,'4-6'),(14,'12-2');
-- each booked visit already holds a slot (10 of 12 used)
INSERT INTO schedule (customer_id, technician_id, visit_date, slot, reason)
SELECT g, (g-1)%3+1, CURRENT_DATE+1, (ARRAY['10-12','12-2','2-4','4-6'])[(g-1)/3+1], 'Original booking'
FROM generate_series(1,10) g;
