# Nash benchmark kit

Build Nash with `-d:release`, then:

    python3 bench.py --nash /path/to/nash
    python3 bench.py --nash /path/to/nash --scaling
    python3 bench.py --nash /path/to/nash --save before.json     # before a change
    python3 bench.py --nash /path/to/nash --compare before.json  # after it

| case | what it stresses |
|---|---|
| startup | time to start and run almost nothing (matters for short scripts) |
| loop_math | loop and integer arithmetic (the VM core) |
| proc_calls | cost of calling a proc |
| seq_ops | seq append, sort, index |
| seq_pass | passing a seq to a proc (is it copied?) |
| string_read | indexing a long string (is it copied on every read?) |
| text_words | split, join, Table: typical script work |
| objects | object construction and field access |

Reading the result:
- The time is the median of the runs; MB is the peak memory.
- Compare each language's time minus its own `startup` time when a case is short.
- `--scaling` shows the time for 2N divided by the time for N. About x2 is normal
  (x2 log for sorting); about x4 means quadratic, which is the first thing to fix.
  `(small)` means the case is too short to judge: raise N with `--scale 10`.
- FAIL with "wrong output" or an error is a finding too: keep the message.

The `.nash` files are also the NimScript programs (bench.py adds the imports).
Close other heavy programs and compare only results from the same machine.
