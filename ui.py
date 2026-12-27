import os, queue, threading
import streamlit as st
from dotenv import load_dotenv
load_dotenv()
from app import db, graph as agents

# The agents use input()/print(). Here we swap those for queues so the browser can drive them.
if not hasattr(agents, "bridge"):
    agents.bridge = {}

    def say(state, text):
        db.log("transcripts", customer_id=state["customer_id"], who="agent", text=text)
        agents.bridge[state["customer_id"]][1].put(("Agent", text))

    def hear(state):
        inbox, outbox = agents.bridge[state["customer_id"]]
        outbox.put(("WAIT", ""))
        text = inbox.get().strip()
        db.log("transcripts", customer_id=state["customer_id"], who="customer", text=text)
        return text

    agents.say, agents.hear = say, hear

def run(cid, name, outbox):
    try:
        result = agents.graph.invoke({"customer_id": cid, "name": name}, {"run_name": f"visit-{cid}"})
        if result.get("human_reason"):
            outbox.put(("Human handoff", result["human_reason"]))
    except Exception as e:
        outbox.put(("Error", str(e)[:300]))
    outbox.put(("END", ""))

def drain():
    """Collect agent messages until it needs a reply or the call ends."""
    call = st.session_state.call
    while True:
        who, text = call["out"].get(timeout=90)
        if who in ("WAIT", "END"):
            call["done"] = who == "END"
            return
        call["log"].append((who, text))

def reply(text):
    call = st.session_state.call
    call["log"].append(("Customer", text or "(no answer)"))
    call["in"].put(text)
    drain()

calls = st.session_state.setdefault("calls", [])
st.title("Repair Visit Voice Agent")

with st.sidebar:
    if st.button("Reset demo data"):
        db.pg.execute(open("schema.sql").read())
        for c in ("transcripts", "extracted", "decisions"):
            db.mongo[c].drop()
        st.session_state.clear()
        st.rerun()
    good_model = st.session_state.setdefault("model", os.getenv("MODEL", ""))
    broken = st.checkbox("Simulate model failure (for failed trace)")
    os.environ["MODEL"] = "google_genai:wrong-model" if broken else good_model

    customers = db.q("""SELECT c.id, c.name FROM visits v JOIN customers c ON c.id=v.customer_id
                        ORDER BY c.id""")
    picked = st.selectbox("Customer", customers, format_func=lambda r: r[1])
    busy = "call" in st.session_state and not st.session_state.call["done"]
    if st.button("Start call", type="primary", disabled=busy):
        cid, name = picked
        call = {"name": name, "in": queue.Queue(), "out": queue.Queue(), "log": [], "done": False}
        agents.bridge[cid] = (call["in"], call["out"])
        st.session_state.call = call
        calls.append(call)
        threading.Thread(target=run, args=(cid, name, call["out"]), daemon=True).start()
        drain()
        st.rerun()

call_tab, schedule_tab, human_tab = st.tabs(["Call", "Schedule", "Human queue"])

with call_tab:
    call = st.session_state.get("call")
    if not call:
        st.info("Pick a customer and press Start call.")
    else:
        st.subheader(call["name"])
        for who, text in call["log"]:
            with st.chat_message("user" if who == "Customer" else "assistant"):
                st.write(f"**{who}:** {text}")
        if call["done"]:
            st.success("Call ended")
        else:
            for col, (label, value) in zip(st.columns(4), [("1", "1"), ("2", "2"), ("3", "3"), ("No answer", "")]):
                if col.button(label):
                    reply(value)
                    st.rerun()
            if text := st.chat_input("Type the customer's reply"):
                reply(text)
                st.rerun()

with schedule_tab:
    if st.button("Fill free slots from waiting list"):
        for wid, cid, pref in db.q("SELECT id, customer_id, preferred_slot FROM waiting_list ORDER BY id"):
            if pref in db.free_slots() and db.book(cid, pref, "Filled from waiting list; needs confirmation call"):
                db.q("DELETE FROM waiting_list WHERE id=%s", wid)
                db.log("decisions", customer_id=cid, reason=f"Waiting list moved to {pref}", to_human=False)
    rows = db.q("""SELECT t.name, s.slot, c.name, s.reason FROM schedule s
        JOIN technicians t ON t.id=s.technician_id JOIN customers c ON c.id=s.customer_id
        WHERE s.visit_date=CURRENT_DATE+1
        ORDER BY t.name, array_position(ARRAY['10-12','12-2','2-4','4-6'], s.slot)""")
    st.table([dict(zip(["Technician", "Slot", "Customer", "Reason"], r)) for r in rows])

with human_tab:
    st.table(list(db.mongo.decisions.find({"to_human": True}, {"_id": 0, "customer_id": 1, "reason": 1})))

if calls:
    report = "# Call results\n" + "".join(
        f"\n## {c['name']}\n" + "".join(f"- {w}: {t}\n" for w, t in c["log"]) for c in calls)
    st.sidebar.download_button("Download call results", report, "call_results.md")
