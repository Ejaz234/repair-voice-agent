# Repair Visit Voice AI Agent
 
An AI agent system that "calls" customers to confirm tomorrow's repair visits, collects details in Hindi or English, builds the technician schedule and hands unclear or urgent cases to a human. Calls are simulated in text. All data is mock data.
 
## How it works
| Part | Job |
|---|---|
| Calling agent | "Press 1 to confirm, 2 to cancel, 3 to reschedule"; 3 attempts for wrong key or no answer |
| Detail agent | Gets problem, landmark and time slot; turns replies into structured JSON |
| Decision agent | Books or frees slots and records a one-line reason |
| Human handoff | Urgent, unclear, unanswered and do-not-call cases |
 
**Tools:** LangGraph (state and routing), LangChain (Gemini calls, structured output), RAG (BM25 search over `faq.txt`), LangSmith (tracing), PostgreSQL, MongoDB, Streamlit.
 
## Setup (Windows)
Needs Python 3.10+, Docker Desktop, a Gemini API key and a LangSmith key.
 
1. Clone the repository and open the folder.
2. Start the databases (PostgreSQL on port 5433, MongoDB on 27017):
 
       docker compose up -d
 
3. Install the packages:
 
       python -m venv .venv
       .venv\Scripts\activate
       pip install -r requirements.txt
 
4. Create your settings file, then add your keys:
 
       copy .env.example .env
 
   For a LangSmith account in the AWS region, also add `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com`.
 
On macOS or Linux, use `source .venv/bin/activate` and `cp`.
 
## Run
    streamlit run ui.py      # browser demo
    python main.py --reset   # terminal version
    python run_tests.py      # runs the 8 test cases (resets data)
 
In the terminal version, press Enter on an empty line for "no answer".
 
## Why each database
**PostgreSQL** holds customers, visits, technicians, waiting list, call responses and the schedule. These records are related and need strict rules.
 
**MongoDB** holds transcripts, extracted JSON and decision logs. These are documents whose fields vary from call to call.
 
**No double booking:** `UNIQUE (technician_id, visit_date, slot)` in `schema.sql` makes the database reject a second booking.
 
## Demo queries
Table schema:
 
    docker compose exec postgres psql -U postgres -d repair -c "\d schedule"
 
Tomorrow's schedule by technician:
 
    docker compose exec postgres psql -U postgres -d repair -c "SELECT t.name, s.slot, c.name, s.reason FROM schedule s JOIN technicians t ON t.id=s.technician_id JOIN customers c ON c.id=s.customer_id WHERE s.visit_date=CURRENT_DATE+1 ORDER BY t.name, s.slot"
 
One saved document, and cases sent to a human:
 
    docker compose exec mongo mongosh repair --eval "db.extracted.findOne()"
    docker compose exec mongo mongosh repair --eval "db.decisions.find({to_human:true})"
 
## Project structure
    app/graph.py   agents and LangGraph routing
    app/llm.py     structured output and RAG
    app/db.py      database access and booking
    ui.py          Streamlit screen
    main.py        terminal run and waiting list filling
    run_tests.py   8 test cases
    schema.sql     tables and mock data
    faq.txt        FAQ and price list
 
## Deliverables
- [Flow diagram](docs/flow.md)
- [Integration design](docs/integration.md)
- [Test results](docs/test_results.md)
- [JSONL samples](data/samples.jsonl)
- Demo video: (https://youtu.be/kK5KGz9guaw)
- Successful LangSmith trace: (https://aws.smith.langchain.com/public/3475af58-f5c6-4e4c-bbe8-c3a8a5df61ad/r/01a2b840-713a-718a-9a57-10ae013f0936?start_time=2026-12-27T16%3A06%3A00.762579Z)
- Failed LangSmith trace: (https://aws.smith.langchain.com/public/3475af58-f5c6-4e4c-bbe8-c3a8a5df61ad/r/01a2b840-713a-718a-9a57-10ae013f0936?start_time=2026-12-27T16%3A06%3A00.762579Z)
 
## Limitations
- No real telephony or speech input.
- Waiting list bookings still need a confirmation call.
- Retries and webhooks in the integration design are not implemented.
