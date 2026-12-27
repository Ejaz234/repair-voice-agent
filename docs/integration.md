# Integration design (design only, not implemented)

```mermaid
flowchart LR
  B[Booking platform] -->|webhook: visit.booked / changed| A[Agent API]
  A --> Q[Job queue] --> G[LangGraph agents]
  T[Telephony provider] <-->|call, keys, speech| G
  G --> P[(PostgreSQL)]
  G --> M[(MongoDB)]
  G -->|PATCH visit, POST schedule| B
  G --> H[Human dashboard]
```

**APIs**
- `POST /webhooks/booking`: platform sends new or changed visits.
- `POST /webhooks/call-status`: telephony sends answered, no answer, key pressed.
- `PATCH /visits/{id}` and `POST /schedules` on the platform: send results back.

**Tables:** customers, visits, technicians, waiting_list, call_responses, schedule. Add `processed_events(event_id UNIQUE)`.

| Failure | Handling |
|---|---|
| Duplicate webhook | Ignore event_id already processed |
| Call or LLM error | Retry 3 times with backoff, then human queue |
| Platform API down | Keep in an outbox table and resend |
| Two bookings for one slot | UNIQUE(technician, date, slot) rejects the second |
| Database down | Stop new calls and alert staff |
