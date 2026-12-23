# 28 str-share: string copies at proc calls

Status: PLANNED. No source change yet. Reopens 26 S4 and Q2 of 27.

## 28.1 Measured (maintainer, zig cc / static musl, 20 000 calls of a proc that returns one character)

| string length | value param | `var` param | read of a global |
|---|---|---|---|
| 131072 | 0.048 s | 0.192 s | 0.006 s |
| 262144 | 0.100 s | 0.391 s | 0.006 s |
| 524288 | 0.210 s | 0.834 s | 0.007 s |

Both parameter forms are linear in the length; `var` costs about 4 times more. Workaround today: read a global.

## 28.2 Causes

* Value param: reading a local or global `string` to pass it returns a `Val` with a copy of the whole string
  (14, `ekIdent`; 26 S3b removed the second copy).
* `var` param (read in 12, `callProc`): about four copies per call: the argument, `writeBacks.orig`, the value taken
  from the callee slot, and `assignLVal`. S0 (`str-share-s0-var-copies`, delivered, not measured) leaves the first
  one for a plain local or global; other targets (field, element) still copy in `assignLVal`. Test n723.

**S0 result** (maintainer, non-PGO build; 637 tests, 34 REPL tests, `check_sync.py` in sync). Kept.

| string length | value param | `var` param after S0 |
|---|---|---|
| 131072 | 0.060 s | 0.056 s |
| 262144 | 0.105 s | 0.107 s |
| 524288 | 0.213 s | 0.230 s |

Both are still linear in the length (the one copy of the argument). Next: S1.

## 28.3 Steps

| Step | Work | Go on when |
|---|---|---|
| S0 | Read the `var` argument path (12-15) and fix its extra copies, one patch | always |
| S1 | Prototype outside the VM: a boxed, copy-on-write string in a `Val`-like object. Measure creation of many small strings, append in a loop, pass to a proc | after S0 |
| S2 | Choose: shared storage for all strings, only long ones, or lending the string to the callee for local arguments | S1 numbers |
| S3 | Implement, one patch per step, all uses of `vStr` | maintainer's yes |

## 28.4 Risks and unknowns

* In-place append (`add`, `&=`, `str_append`) must stay linear: a box that is copied on every write breaks it, so the
  owner must know whether it is unique. Whether Nim 2.4 offers a usable test for that is NOT verified (S1).
* One more allocation per string can slow `text_words`. No case may get more than 5% slower.
* Lending: `f(s, s)`, a closure that captures the caller's local and exceptions must see the right value.

## 28.5 Gate and handoff

Target: `str_param` time does not grow with the length. Keep rules of 27.4.
A new chat needs: this file, `ARCHITECTURE.md`, `docs/COLLABORATION.md`, `interfaces.txt`, `tools.txt`, ALL of `src/`
(pack with the commit hash). First message: "Do roadmap 28, start at S0."
