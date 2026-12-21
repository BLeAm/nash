template calc(body: untyped): int =
  var result {.inject.}: int = 0
  body
  result

var res = calc:
  result = 1+2

echo res
