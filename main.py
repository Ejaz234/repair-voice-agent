import sys
from dotenv import load_dotenv
load_dotenv()
from app import db
from app.graph import graph

if "--reset" in sys.argv:
    db.pg.execute(open("schema.sql").read())
    for c in ("transcripts", "extracted", "decisions"):
        db.mongo[c].drop()

rows = db.q("""SELECT c.id, c.name FROM visits v JOIN customers c ON c.id=v.customer_id
               WHERE v.status='booked' AND NOT c.do_not_call ORDER BY c.id""")
for cid, name in rows:
    print(f"\n--- Calling {name} ---")
    graph.invoke({"customer_id": cid, "name": name}, {"run_name": f"visit-{cid}"})

# fill freed slots from the waiting list
for wid, cid, pref in db.q("SELECT id, customer_id, preferred_slot FROM waiting_list ORDER BY id"):
    if pref in db.free_slots() and db.book(cid, pref, "Filled from waiting list; needs confirmation call"):
        db.q("DELETE FROM waiting_list WHERE id=%s", wid)
        db.log("decisions", customer_id=cid, reason=f"Waiting list moved to {pref}", to_human=False)

print("\nTomorrow's schedule by technician")
for row in db.q("""SELECT t.name, s.slot, c.name, s.reason FROM schedule s
    JOIN technicians t ON t.id=s.technician_id JOIN customers c ON c.id=s.customer_id
    WHERE s.visit_date=CURRENT_DATE+1
    ORDER BY t.name, array_position(ARRAY['10-12','12-2','2-4','4-6'], s.slot)"""):
    print(" | ".join(row))
print("\nSent to human:")
for d in db.mongo.decisions.find({"to_human": True}, {"_id": 0, "customer_id": 1, "reason": 1}):
    print(d)
