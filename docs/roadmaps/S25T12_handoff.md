# Round T12 (`tmpl-12-typedesc`) — hand-off note

**State: written, NOT compiled, NOT run.** Every expected output below is computed by hand (R2). Base: the pack of rev 165
(10 and 22 as uploaded). Apply: `python3 tools/patch_tmpl12.py --dry-run`, then without the flag, from the repository root
(all 26 operations were checked against the uploaded 10 and 22: every anchor matches once).

## Decision D19 (F16b closed)
* F16b verified by the maintainer's REPL: `default(int)` and `sizeof` do not exist in Nash; `float(x)` works; `F(3)` for
  `type F = float` and `T(x)` with a bound `T` fail with `Undeclared identifier` (outside templates too). The only type-as-value
  use is a conversion by a literal builtin name, so T12 needs **no new value kind**: it is built.
* A `typedesc` parameter takes a TYPE expression (`exprToType`, the resolver of `f[int](x)`). The name is bound with
  `bindTypeParams` (T7 mechanism) for picking, argument checks, result-type check and expansion; the argument tokens are ALSO
  pasted at each use of the parameter (like `untyped`), so `T(x)` in a body is `float(x)` for the argument `float`.
* A default is allowed (`T: typedesc = float`). An argument that is not a type is a TypeError naming the parameter; among
  overloads a value makes that candidate not match; a type scores +2 (beats `untyped` +1). A `:` block cannot go to it.
* Not added: `default(T)`, `sizeof(T)`, `T(x)` for aliases / composite types (a separate gap of the call path in 10 and
  `checkBuiltinCall` in 09, same as `F(x)` today).

## Code (10 only; 07, 11 unchanged)
`tmplIsTypedesc`, `tmplHasTypedesc`; `tmplSigKey` (`typedesc;`); `tmplTypedescType`; `expandTemplateStmts` (checks the argument
as a type, still pastes it); `bindTemplateGenerics` (also binds typedesc names; the generic part is unchanged);
`matchTemplateCand` (binds when the template has a typedesc parameter; +2 score). Manual (22): a paragraph in the Templates
part and the limits note.

## Tests n650-n659 (tests/new)
n650 declaration template with `v: T` (int, string, seq[int], float) -> `6 / hi! / 3 / 2.5`; n651 `T` as result type and
`T(0)` -> `0 / 0.0`; n652 typedesc vs untyped overload -> `typedesc / untyped / typedesc`; n653 `T(x)` -> `3.0 / 7`;
n654 default `typedesc = float` -> `4.0 / 4`; n655 object type `Point` -> `3`; n656 two typedesc parameters -> `4 four / two 2`;
n657 value for typedesc (error `must be a type`); n658 unknown type (error `Unknown type 'Foo'`); n659 `t:` block for a
typedesc parameter (error `cannot receive a ':' block`).

## Look first if a test fails
1. n651 / n653: `int(0)` / `int(7)` as a builtin conversion (not seen: 09 was not in the pack).
2. n652: `which(5)` must make the typedesc candidate NOT match (the bind error is caught in `matchTemplateCand`).
3. n654: the default `float` tokens come from `tmplDefaultTokens` in the bind and again in `expandTemplateStmts`.
4. n655: `T(x: 1, y: 2)` pasted as `Point(x: 1, y: 2)` (the object-construction path of `ekCall`).
5. Error text: `err.msg &=` appends the note before the existing `(in template '...')` suffix.

## Docs still to write (the docs files were not in the pack; arch.txt only)
* Revision line (rev 166) and history entry; 25.5 T12 row -> done (D19), 25.7 row, 25.9 hand-off, DECISIONS D19.
* Replace `typedesc` in the "Not supported" lists (section 25 summary, LIMITATIONS, the row of `bind, mixin, ...`, the
  "Templates" note near arch.txt line 1184) with the D19 text above; tests line `n650-n659`.
* Next after the maintainer runs it: a docs-only confirmation patch (as T8-T11), and the optional round for `F(x)` / `T(x)`.
