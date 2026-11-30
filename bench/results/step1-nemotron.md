# Benchmark: step1-nemotron

- model: nvidia/nemotron-3-ultra-550b-a55b:free
- commit(s): 12db68e
- tasks: 3, runs: 3
- score = hidden tests green on the agent's code. Small sample (3 tasks): not a general success rate.

| task | runs | agent DONE | hidden green | false green | avg fix rounds | avg requests | avg seconds |
|---|---|---|---|---|---|---|---|
| due_date | 1 | 1/1 | 1/1 | 0 | 0.0 | 2.0 | 54 |
| priority | 1 | 1/1 | 1/1 | 0 | 0.0 | 2.0 | 62 |
| unique_ids | 1 | 1/1 | 1/1 | 0 | 0.0 | 2.0 | 32 |
| **total** | 3 | 3/3 | 3/3 | 0 | 0.0 | 2.0 | 49 |
