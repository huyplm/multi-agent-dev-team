# Benchmark: step1-nemotron

- model: nvidia/nemotron-3-ultra-550b-a55b:free
- commit(s): 12db68e, 94d0ad9
- tasks: 6, runs: 6
- score = hidden tests green on the agent's code. Small sample (6 tasks): not a general success rate.

| task | runs | agent DONE | hidden green | false green | avg fix rounds | avg requests | avg seconds |
|---|---|---|---|---|---|---|---|
| due_date | 1 | 1/1 | 1/1 | 0 | 0.0 | 2.0 | 54 |
| priority | 1 | 1/1 | 1/1 | 0 | 0.0 | 2.0 | 62 |
| quick_add | 1 | 1/1 | 0/1 | 1 | 1.0 | 3.0 | 180 |
| recurring | 1 | 1/1 | 0/1 | 1 | 1.0 | 3.0 | 538 |
| undo_history | 1 | 1/1 | 0/1 | 1 | 1.0 | 3.0 | 220 |
| unique_ids | 1 | 1/1 | 1/1 | 0 | 0.0 | 2.0 | 32 |
| **total** | 6 | 6/6 | 3/6 | 3 | 0.5 | 2.5 | 181 |
