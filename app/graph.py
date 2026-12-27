from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from . import db, llm

class State(TypedDict, total=False):
    customer_id: int
    name: str
    choice: str          # confirm / cancel / reschedule / failed
    details: dict
    human_reason: str

URGENT_WORDS = ("burn", "smoke", "spark", "shock", "jalne", "dhuan", "जलने", "धुआं")

def say(state, text):
    print("Agent:", text)
    db.log("transcripts", customer_id=state["customer_id"], who="agent", text=text)

def hear(state):
    text = input(f"{state['name']}: ").strip()
    db.log("transcripts", customer_id=state["customer_id"], who="customer", text=text)
    return text

def stop_calling(state):
    db.q("UPDATE customers SET do_not_call=TRUE WHERE id=%s", state["customer_id"])
    say(state, "Sorry for the trouble. We will not call you again.")
    return {"human_reason": "Asked not to be called; check if the visit is still wanted"}

def call_agent(state):
    say(state, "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.")
    for _ in range(3):
        key = hear(state)    # empty line = no answer
        db.q("INSERT INTO call_responses (customer_id,response) VALUES (%s,%s)",
             state["customer_id"], key or "no_answer")
        if "do not call" in key.lower():
            return {"choice": "failed", **stop_calling(state)}
        if key in ("1", "2", "3"):
            choice = {"1": "confirm", "2": "cancel", "3": "reschedule"}[key]
            say(state, {"confirm": "Thank you, noted.", "cancel": "Your visit will be cancelled.",
                        "reschedule": "Sure, let us pick a new time."}[choice])
            return {"choice": choice}
        say(state, "Sorry, please press 1, 2 or 3." if key else "Trying again.")
    return {"choice": "failed", "human_reason": "No valid response after 3 attempts"}

def detail_agent(state):
    d, questions = {}, ["What is the problem with the appliance?",
                        "Please tell a landmark near your address.",
                        f"Which time slot do you prefer? {', '.join(db.SLOTS)}"]
    for prompt in questions:
        say(state, prompt)
        text = hear(state)
        r = llm.extract(text)
        db.log("extracted", customer_id=state["customer_id"], text=text, data=r.model_dump())
        d.update({k: v for k, v in r.model_dump().items() if v not in (None, False)})
        if r.do_not_call:
            return {"details": d, **stop_calling(state)}
        if r.urgent or any(w in text.lower() for w in URGENT_WORDS):
            say(state, "Please switch off and unplug it only if safe. Our team will call you now.")
            return {"details": d, "human_reason": "URGENT: possible safety hazard"}
        if r.not_home:
            say(state, "You may not be home. Press 2 to cancel or 3 to reschedule.")
            key = hear(state)
            if key == "2":
                return {"details": d, "choice": "cancel"}
            if key != "3":
                return {"details": d, "human_reason": "Unclear whether customer will be home"}
            d.pop("slot", None)
            state = {**state, "choice": "reschedule"}
        if r.question:
            reply = llm.answer(r.question)
            if "UNKNOWN" in reply or "cost" in r.question.lower():
                say(state, "I do not know the exact answer. Our team will call you.")
                d["open_question"] = r.question
            else:
                say(state, reply)
    if d.get("tentative") or not d.get("slot"):
        say(state, f"Please confirm one exact slot: {', '.join(db.SLOTS)}")
        d["slot"] = hear(state)
        if d["slot"] not in db.SLOTS:
            return {"details": d, "human_reason": "Time preference unclear"}
    out = {"details": d, "choice": state["choice"]}
    if d.get("open_question"):
        out["human_reason"] = "Unanswered question: " + d["open_question"]
    return out

def decision_agent(state):
    cid = state["customer_id"]
    if state["choice"] == "cancel":
        db.q("DELETE FROM schedule WHERE customer_id=%s", cid)
        db.q("UPDATE visits SET status='cancelled' WHERE customer_id=%s", cid)
        reason = "Cancelled by customer; slot freed"
    else:
        slot = state["details"]["slot"]
        reason = f"Customer chose {slot}"
        while not db.book(cid, slot, reason):
            free = db.free_slots()
            say(state, f"Sorry, {slot} is full. Free slots: {', '.join(free) or 'none'}")
            slot = hear(state)
            if slot not in free:
                return {"human_reason": "Requested slot is full"}
            reason = f"Customer chose {slot} after first choice was full"
        db.q("UPDATE visits SET status='confirmed' WHERE customer_id=%s", cid)
        say(state, f"Your visit is booked for {slot}.")
    db.log("decisions", customer_id=cid, reason=reason, to_human=False)
    return {}

def human(state):
    db.log("decisions", customer_id=state["customer_id"], reason=state["human_reason"], to_human=True)
    print("[HUMAN HANDOFF]", state["human_reason"])
    return {}

g = StateGraph(State)
for name, fn in [("call", call_agent), ("detail", detail_agent), ("decide", decision_agent), ("human", human)]:
    g.add_node(name, fn)
g.add_edge(START, "call")
g.add_conditional_edges("call", lambda s: {"failed": "human", "cancel": "decide"}.get(s["choice"], "detail"),
                        ["human", "decide", "detail"])
# urgent / unclear go straight to human; a pure open question still gets booked first
g.add_conditional_edges("detail", lambda s: "human" if s.get("human_reason", "").startswith(("URGENT", "Asked", "Unclear", "Time")) else "decide",
                        ["human", "decide"])
g.add_conditional_edges("decide", lambda s: "human" if s.get("human_reason") else END, ["human", END])
g.add_edge("human", END)
graph = g.compile()
