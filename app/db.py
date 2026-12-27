from datetime import datetime, timezone
import psycopg
from pymongo import MongoClient

pg = psycopg.connect("postgresql://postgres:dev@localhost:5433/repair", autocommit=True)
mongo = MongoClient("mongodb://localhost:27017").repair
SLOTS = ["10-12", "12-2", "2-4", "4-6"]

def q(sql, *args):
    cur = pg.execute(sql, args)
    return cur.fetchall() if cur.description else []

def log(collection, **doc):
    mongo[collection].insert_one({**doc, "at": datetime.now(timezone.utc)})

def free_slots():
    return [s for s in SLOTS if q(
        "SELECT count(*) FROM schedule WHERE slot=%s AND visit_date=CURRENT_DATE+1", s)[0][0]
        < q("SELECT count(*) FROM technicians")[0][0]]

def book(customer_id, slot, reason):
    """Book or move a customer. The UNIQUE constraint blocks double booking."""
    for (tech,) in q("SELECT id FROM technicians ORDER BY id"):
        try:
            q("""INSERT INTO schedule (customer_id,technician_id,visit_date,slot,reason)
                 VALUES (%s,%s,CURRENT_DATE+1,%s,%s)
                 ON CONFLICT (customer_id,visit_date) DO UPDATE
                 SET technician_id=EXCLUDED.technician_id, slot=EXCLUDED.slot, reason=EXCLUDED.reason""",
              customer_id, tech, slot, reason)
            return True
        except psycopg.errors.UniqueViolation:
            continue
    return False
