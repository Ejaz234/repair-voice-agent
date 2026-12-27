# Agent flow

```mermaid
flowchart TD
  S([Start: one visit]) --> C[Call agent: press 1, 2 or 3]
  C -->|1 or 3| D[Detail agent: problem, landmark, slot]
  C -->|2| X[Decision agent: free or book slot]
  C -->|no valid reply or do not call| H[Human handoff]
  D -->|urgent, unclear, do not call| H
  D -->|details complete| X
  D -->|not home, chooses cancel| X
  X -->|slot problem or open question| H
  X -->|done| E([End])
  H --> E
  E --> W[After all calls: fill free slots from waiting list]
```
