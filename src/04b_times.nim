# ==============================================================================
# 4b. Date and time (native): DateTime, Duration, TimeInterval, Timezone, Month, WeekDay
# ==============================================================================
# NOTE(design): the values are ordinary object/enum Vals (no new TypeKind/ValKind, R9): DateTime, Duration,
# TimeInterval and Timezone are `tkObject` types with a FIXED field layout (read by index below), Month and
# WeekDay are `tkEnum` types. The types are registered in newTypeChecker (08); the builtins are typed in 09 and
# run in 13 through tmSigOf / evalTimeBuiltin; the operators + - * < <= == > >= != are lowered in 10 to the
# internal builtins timeAdd/timeSub/timeMul/timeNeg/timeLt/timeLe/timeEq (like the set operators).
# Calendar arithmetic is done here (proleptic Gregorian, any int year); Nim's std/times is used only for the clock
# and for the UTC offset (with DST) of the machine's local zone at an instant.

const
  tmMonthNames = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                  "October", "November", "December"]
  tmMonthShort = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
  tmDayNames = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
  tmDayShort = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
  tmMonthLen = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
  tmOpNames = ["timeAdd", "timeSub", "timeMul", "timeNeg", "timeLt", "timeLe", "timeEq"]

let
  tMonth = NType(kind: tkEnum, enumName: "Month", enumMembers: @["mJan", "mFeb", "mMar", "mApr", "mMay", "mJun",
                                                                 "mJul", "mAug", "mSep", "mOct", "mNov", "mDec"])
  tWeekDay = NType(kind: tkEnum, enumName: "WeekDay", enumMembers: @["dMon", "dTue", "dWed", "dThu", "dFri",
                                                                     "dSat", "dSun"])
  tTimezone = NType(kind: tkObject, objName: "Timezone", objFields: @[
    ObjectFieldDef(name: "name", typ: tStr), ObjectFieldDef(name: "kind", typ: tInt),
    ObjectFieldDef(name: "east", typ: tInt)])
  tDateTime = NType(kind: tkObject, objName: "DateTime", objFields: @[
    ObjectFieldDef(name: "year", typ: tInt), ObjectFieldDef(name: "month", typ: tMonth),
    ObjectFieldDef(name: "monthday", typ: tInt), ObjectFieldDef(name: "hour", typ: tInt),
    ObjectFieldDef(name: "minute", typ: tInt), ObjectFieldDef(name: "second", typ: tInt),
    ObjectFieldDef(name: "nanosecond", typ: tInt), ObjectFieldDef(name: "weekday", typ: tWeekDay),
    ObjectFieldDef(name: "yearday", typ: tInt), ObjectFieldDef(name: "isDst", typ: tBool),
    ObjectFieldDef(name: "utcOffset", typ: tInt), ObjectFieldDef(name: "zone", typ: tTimezone)])
  tDuration = NType(kind: tkObject, objName: "Duration", objFields: @[
    ObjectFieldDef(name: "secs", typ: tInt), ObjectFieldDef(name: "nanos", typ: tInt)])
  tTimeInterval = NType(kind: tkObject, objName: "TimeInterval", objFields: @[
    ObjectFieldDef(name: "nanoseconds", typ: tInt), ObjectFieldDef(name: "microseconds", typ: tInt),
    ObjectFieldDef(name: "milliseconds", typ: tInt), ObjectFieldDef(name: "seconds", typ: tInt),
    ObjectFieldDef(name: "minutes", typ: tInt), ObjectFieldDef(name: "hours", typ: tInt),
    ObjectFieldDef(name: "days", typ: tInt), ObjectFieldDef(name: "weeks", typ: tInt),
    ObjectFieldDef(name: "months", typ: tInt), ObjectFieldDef(name: "years", typ: tInt)])

type
  TmZone = object
    kind: int          # 0 = UTC, 1 = the machine's local zone, 2 = fixed offset
    east: int          # seconds east of UTC (kind 2 only)
  TmDT = object
    year, month, monthday, hour, minute, second, nanosecond: int
    off: int           # UTC offset in seconds, EAST of UTC (the DateTime field utcOffset has Nim's sign: west)
    dst: bool
    zone: TmZone
  TmDur = object
    secs, nanos: int   # 0 <= nanos < 1_000_000_000, the sign lives in secs
  TmInt = object      # TimeInterval
    nanoseconds, microseconds, milliseconds, seconds, minutes, hours, days, weeks, months, years: int

# ---- small helpers ------------------------------------------------------------------------------------------

proc tmI(n: int): Val = Val(kind: vkInt, vInt: n)
proc tmS(s: string): Val = Val(kind: vkStr, vStr: s)
proc tmB(b: bool): Val = Val(kind: vkBool, vBool: b)

proc tmFail(line: int, msg: string) {.noreturn.} =
  rfail(msg, line, "ValueError")

# floor division for a positive divisor (div truncates towards zero)
proc tmFloorDiv(a, b: int): int =
  if a >= 0: a div b else: -((-a + b - 1) div b)

proc tmFloorMod(a, b: int): int = a - tmFloorDiv(a, b) * b

proc tmPad(n: int, width: int): string =
  let neg = n < 0
  let sign = if neg: "-" else: ""
  var s = $(if neg: -n else: n)
  while s.len < width: s = "0" & s
  sign & s

proc tmPow10(n: int): int =
  result = 1
  for i in 0 ..< n: result = result * 10

proc tmCharAt(s: string, i: int): string =
  if i >= 0 and i < s.len: $s[i] else: ""

proc tmIsDigit(c: string): bool = c.len == 1 and c[0] in {'0' .. '9'}

# s[lo ..< hi] clamped to the string (Nim raises on out-of-range slices)
proc tmSlice(s: string, lo, hi: int): string =
  let a = max(0, lo)
  let b = min(s.len, hi)
  if a >= b: "" else: s[a ..< b]

proc tmPlural(n: int, name: string): string =
  if n == 1: "1 " & name else: $n & " " & name

proc tmIsLeap(year: int): bool =
  (year mod 4 == 0 and year mod 100 != 0) or year mod 400 == 0

proc tmDaysInMonth(year, month: int): int =
  if month == 2 and tmIsLeap(year): 29 else: tmMonthLen[month - 1]

proc tmValidDate(year, month, day: int): bool =
  month >= 1 and month <= 12 and day >= 1 and day <= tmDaysInMonth(year, month)

# days since 1970-01-01 of a calendar date (Howard Hinnant's days_from_civil)
proc tmDaysFromCivil(year, month, day: int): int =
  let y = if month <= 2: year - 1 else: year
  let era = tmFloorDiv(y, 400)
  let yoe = y - era * 400
  let mp = if month > 2: month - 3 else: month + 9
  let doy = (153 * mp + 2) div 5 + day - 1
  let doe = yoe * 365 + yoe div 4 - yoe div 100 + doy
  era * 146097 + doe - 719468

proc tmCivilFromDays(z: int): (int, int, int) =
  let z2 = z + 719468
  let era = tmFloorDiv(z2, 146097)
  let doe = z2 - era * 146097
  let yoe = (doe - doe div 1460 + doe div 36524 - doe div 146096) div 365
  let doy = doe - (365 * yoe + yoe div 4 - yoe div 100)
  let mp = (5 * doy + 2) div 153
  let dd = doy - (153 * mp + 2) div 5 + 1
  let mm = if mp < 10: mp + 3 else: mp - 9
  (yoe + era * 400 + (if mm <= 2: 1 else: 0), mm, dd)

# ---- zones and instants -------------------------------------------------------------------------------------

# UTC offset (seconds EAST) and DST flag of the machine's local zone at an instant
proc tmLocalOffset(secs: int): (int, bool) =
  try:
    let d = local(fromUnix(int64(secs)))
    result = (-d.utcOffset, d.isDst)
  except Exception:
    result = (0, false)

proc tmOffsetText(off: int, k: int): string =
  let sign = if off < 0: "-" else: "+"
  let a = if off < 0: -off else: off
  let hh = a div 3600
  let mm = (a mod 3600) div 60
  if k == 1: return sign & $hh
  if k == 2: return sign & tmPad(hh, 2)
  sign & tmPad(hh, 2) & ":" & tmPad(mm, 2)

proc tmZoneName(z: TmZone): string =
  case z.kind
  of 0: "UTC"
  of 1: "Local"
  else: tmOffsetText(z.east, 3)

proc tmZoneVal(z: TmZone): Val =
  var fm = initFieldMap(3)
  fm["name"] = tmS(tmZoneName(z))
  fm["kind"] = tmI(z.kind)
  fm["east"] = tmI(z.east)
  Val(kind: vkObject, vObj: ObjRef(typ: tTimezone, fields: fm))

proc tmReadZone(v: Val): TmZone =
  TmZone(kind: v.vObj.fields.items[1].val.vInt, east: v.vObj.fields.items[2].val.vInt)

# the DateTime that denotes the instant `secs` (+ `nanos`) shown in zone `z`
proc tmFromInstant(secs, nanos: int, z: TmZone): TmDT =
  var off = 0
  var dst = false
  case z.kind
  of 0: discard
  of 2: off = z.east
  else: (off, dst) = tmLocalOffset(secs)
  let shifted = secs + off
  let days = tmFloorDiv(shifted, 86400)
  let sod = shifted - days * 86400
  let (y, m, d) = tmCivilFromDays(days)
  TmDT(year: y, month: m, monthday: d, hour: sod div 3600, minute: (sod mod 3600) div 60, second: sod mod 60,
       nanosecond: nanos, off: off, dst: dst, zone: z)

# instant (unix seconds) of a wall-clock time in zone `z`; local gaps/overlaps use the offset after the change
proc tmWallToUnix(wallAsUtc: int, z: TmZone): int =
  case z.kind
  of 0: wallAsUtc
  of 2: wallAsUtc - z.east
  else:
    let (o1, _) = tmLocalOffset(wallAsUtc)
    let (o2, _) = tmLocalOffset(wallAsUtc - o1)
    wallAsUtc - o2

proc tmFromWall(year, month, monthday, hour, minute, second, nanos: int, z: TmZone): TmDT =
  let wall = tmDaysFromCivil(year, month, monthday) * 86400 + hour * 3600 + minute * 60 + second
  tmFromInstant(tmWallToUnix(wall, z), nanos, z)

proc tmUnix(d: TmDT): int =
  tmDaysFromCivil(d.year, d.month, d.monthday) * 86400 + d.hour * 3600 + d.minute * 60 + d.second - d.off

proc tmWeekDayIndex(d: TmDT): int = tmFloorMod(tmDaysFromCivil(d.year, d.month, d.monthday) + 3, 7)

proc tmYearDay(d: TmDT): int =
  tmDaysFromCivil(d.year, d.month, d.monthday) - tmDaysFromCivil(d.year, 1, 1) + 1

# ---- Val <-> record conversion (the field order is the declaration order of tDateTime & co) ----------------

proc tmDtVal(d: TmDT): Val =
  var fm = initFieldMap(12)
  fm["year"] = tmI(d.year)
  fm["month"] = Val(kind: vkEnum, vEnumOrd: d.month - 1, vEnumType: tMonth)
  fm["monthday"] = tmI(d.monthday)
  fm["hour"] = tmI(d.hour)
  fm["minute"] = tmI(d.minute)
  fm["second"] = tmI(d.second)
  fm["nanosecond"] = tmI(d.nanosecond)
  fm["weekday"] = Val(kind: vkEnum, vEnumOrd: tmWeekDayIndex(d), vEnumType: tWeekDay)
  fm["yearday"] = tmI(tmYearDay(d))
  fm["isDst"] = tmB(d.dst)
  fm["utcOffset"] = tmI(-d.off)
  fm["zone"] = tmZoneVal(d.zone)
  Val(kind: vkObject, vObj: ObjRef(typ: tDateTime, fields: fm))

proc tmValDt(v: Val): TmDT =
  let it = v.vObj.fields.items
  TmDT(year: it[0].val.vInt, month: it[1].val.vEnumOrd + 1, monthday: it[2].val.vInt, hour: it[3].val.vInt,
       minute: it[4].val.vInt, second: it[5].val.vInt, nanosecond: it[6].val.vInt, off: -it[10].val.vInt,
       dst: it[9].val.vBool, zone: tmReadZone(it[11].val))

proc tmDurVal(d: TmDur): Val =
  var fm = initFieldMap(2)
  fm["secs"] = tmI(d.secs)
  fm["nanos"] = tmI(d.nanos)
  Val(kind: vkObject, vObj: ObjRef(typ: tDuration, fields: fm))

proc tmValDur(v: Val): TmDur =
  TmDur(secs: v.vObj.fields.items[0].val.vInt, nanos: v.vObj.fields.items[1].val.vInt)

proc tmIntVal(t: TmInt): Val =
  var fm = initFieldMap(10)
  fm["nanoseconds"] = tmI(t.nanoseconds)
  fm["microseconds"] = tmI(t.microseconds)
  fm["milliseconds"] = tmI(t.milliseconds)
  fm["seconds"] = tmI(t.seconds)
  fm["minutes"] = tmI(t.minutes)
  fm["hours"] = tmI(t.hours)
  fm["days"] = tmI(t.days)
  fm["weeks"] = tmI(t.weeks)
  fm["months"] = tmI(t.months)
  fm["years"] = tmI(t.years)
  Val(kind: vkObject, vObj: ObjRef(typ: tTimeInterval, fields: fm))

proc tmValInt(v: Val): TmInt =
  let it = v.vObj.fields.items
  TmInt(nanoseconds: it[0].val.vInt, microseconds: it[1].val.vInt, milliseconds: it[2].val.vInt,
        seconds: it[3].val.vInt, minutes: it[4].val.vInt, hours: it[5].val.vInt, days: it[6].val.vInt,
        weeks: it[7].val.vInt, months: it[8].val.vInt, years: it[9].val.vInt)

# ---- Duration -----------------------------------------------------------------------------------------------

proc tmDur(secs, nanos: int): TmDur =
  let carry = tmFloorDiv(nanos, 1_000_000_000)
  TmDur(secs: secs + carry, nanos: nanos - carry * 1_000_000_000)

proc tmDurMag(d: TmDur): TmDur =
  if d.secs < 0: tmDur(-d.secs, -d.nanos) else: d

# the in* accessors truncate towards zero: -1.5 s is -1 second and -1500 milliseconds
proc tmDurIn(d: TmDur, unit: string): int =
  let m = tmDurMag(d)
  var v = 0
  case unit
  of "inNanoseconds": v = m.secs * 1_000_000_000 + m.nanos
  of "inMicroseconds": v = m.secs * 1_000_000 + m.nanos div 1000
  of "inMilliseconds": v = m.secs * 1000 + m.nanos div 1_000_000
  of "inSeconds": v = m.secs
  of "inMinutes": v = m.secs div 60
  of "inHours": v = m.secs div 3600
  of "inDays": v = m.secs div 86400
  else: v = m.secs div 604800
  if d.secs < 0: -v else: v

proc tmJoinParts(parts: seq[string]): string =
  for i in 0 ..< parts.len:
    if i > 0: result.add(if i == parts.len - 1: " and " else: ", ")
    result.add(parts[i])

# "1 week, 2 days and 3 hours"; zero is "0 nanoseconds"; a negative duration gets a leading "-"
proc tmDurStr(d: TmDur): string =
  if d.secs == 0 and d.nanos == 0: return "0 nanoseconds"
  let m = tmDurMag(d)
  var rest = m.secs
  let w = rest div 604800
  rest -= w * 604800
  let dy = rest div 86400
  rest -= dy * 86400
  let h = rest div 3600
  rest -= h * 3600
  let mi = rest div 60
  let sc = rest - mi * 60
  var parts: seq[string]
  if w > 0: parts.add(tmPlural(w, "week"))
  if dy > 0: parts.add(tmPlural(dy, "day"))
  if h > 0: parts.add(tmPlural(h, "hour"))
  if mi > 0: parts.add(tmPlural(mi, "minute"))
  if sc > 0: parts.add(tmPlural(sc, "second"))
  if m.nanos div 1_000_000 > 0: parts.add(tmPlural(m.nanos div 1_000_000, "millisecond"))
  if (m.nanos div 1000) mod 1000 > 0: parts.add(tmPlural((m.nanos div 1000) mod 1000, "microsecond"))
  if m.nanos mod 1000 > 0: parts.add(tmPlural(m.nanos mod 1000, "nanosecond"))
  (if d.secs < 0: "-" else: "") & tmJoinParts(parts)

proc tmIntStr(t: TmInt): string =
  var parts: seq[string]
  let names = ["year", "month", "week", "day", "hour", "minute", "second", "millisecond", "microsecond", "nanosecond"]
  let vals = [t.years, t.months, t.weeks, t.days, t.hours, t.minutes, t.seconds, t.milliseconds, t.microseconds,
              t.nanoseconds]
  for i in 0 ..< names.len:
    if vals[i] != 0: parts.add(tmPlural(vals[i], names[i]))
  if parts.len == 0: "0 nanoseconds" else: tmJoinParts(parts)

# ---- DateTime arithmetic ------------------------------------------------------------------------------------

proc tmAddDur(d: TmDT, du: TmDur): TmDT =
  var s = tmUnix(d) + du.secs
  var n = d.nanosecond + du.nanos
  if n >= 1_000_000_000:
    s += 1
    n -= 1_000_000_000
  tmFromInstant(s, n, d.zone)

# years/months move the calendar date (the day is clamped to the month), days/weeks move the date keeping the
# wall-clock time, the rest is an exact duration
proc tmAddInterval(d: TmDT, t: TmInt, sign: int): TmDT =
  let total = d.year * 12 + (d.month - 1) + sign * (t.years * 12 + t.months)
  let y = tmFloorDiv(total, 12)
  let m = tmFloorMod(total, 12) + 1
  let day = min(d.monthday, tmDaysInMonth(y, m))
  let (yy, mm, dd) = tmCivilFromDays(tmDaysFromCivil(y, m, day) + sign * (t.weeks * 7 + t.days))
  let base = tmFromWall(yy, mm, dd, d.hour, d.minute, d.second, d.nanosecond, d.zone)
  let exact = tmDur(sign * (t.hours * 3600 + t.minutes * 60 + t.seconds),
                    sign * (t.milliseconds * 1_000_000 + t.microseconds * 1000 + t.nanoseconds))
  tmAddDur(base, exact)

proc tmCmpDt(a, b: TmDT): int =
  let ua = tmUnix(a)
  let ub = tmUnix(b)
  if ua != ub: (if ua < ub: -1 else: 1)
  elif a.nanosecond != b.nanosecond: (if a.nanosecond < b.nanosecond: -1 else: 1)
  else: 0

# ---- formatting ---------------------------------------------------------------------------------------------

# ISO 8601: 2024-03-05T14:30:00+07:00, "Z" for a zero offset, a fraction (trailing zeros dropped) when nonzero
proc tmIso(d: TmDT): string =
  result = tmPad(d.year, 4) & "-" & tmPad(d.month, 2) & "-" & tmPad(d.monthday, 2) & "T" &
           tmPad(d.hour, 2) & ":" & tmPad(d.minute, 2) & ":" & tmPad(d.second, 2)
  if d.nanosecond != 0:
    var frac = tmPad(d.nanosecond, 9)
    while frac.len > 1 and frac[^1] == '0': frac.setLen(frac.len - 1)
    result.add("." & frac)
  result.add(if d.off == 0: "Z" else: tmOffsetText(d.off, 3))

type TmTok = object
  isLit: bool
  text: string

proc tmMaxRun(c: char): int =
  case c
  of 'y', 'M', 'd': 4
  of 'f': 9
  of 'z': 3
  else: 2

# splits a format pattern into literal pieces and token runs ('...' quotes literal text, '' is a quote)
proc tmTokenize(pattern: string, line: int): seq[TmTok] =
  var lit = ""
  var i = 0
  while i < pattern.len:
    let c = pattern[i]
    if c == '\'':
      if i + 1 < pattern.len and pattern[i + 1] == '\'':
        lit.add('\'')
        i += 2
      else:
        i += 1
        var closed = false
        while i < pattern.len and not closed:
          if pattern[i] == '\'':
            if i + 1 < pattern.len and pattern[i + 1] == '\'':
              lit.add('\'')
              i += 1
            else:
              closed = true
          else:
            lit.add(pattern[i])
          i += 1
        if not closed: tmFail(line, "unterminated quote in time format: " & pattern)
    elif c in {'y', 'M', 'd', 'H', 'h', 'm', 's', 't', 'f', 'z'}:
      if lit.len > 0:
        result.add(TmTok(isLit: true, text: lit))
        lit = ""
      var j = i
      while j < pattern.len and pattern[j] == c: j += 1
      var left = j - i
      let mx = tmMaxRun(c)
      while left > 0:
        let k = min(left, mx)
        result.add(TmTok(isLit: false, text: repeat(c, k)))
        left -= k
      i = j
    else:
      lit.add(c)
      i += 1
  if lit.len > 0: result.add(TmTok(isLit: true, text: lit))

proc tmFormatToken(d: TmDT, tok: string): string =
  let c = tok[0]
  let k = tok.len
  case c
  of 'y': (if k == 2: tmPad(tmFloorMod(d.year, 100), 2) else: tmPad(d.year, k))
  of 'M':
    if k == 1: $d.month
    elif k == 2: tmPad(d.month, 2)
    elif k == 3: tmMonthShort[d.month - 1]
    else: tmMonthNames[d.month - 1]
  of 'd':
    if k == 1: $d.monthday
    elif k == 2: tmPad(d.monthday, 2)
    elif k == 3: tmDayShort[tmWeekDayIndex(d)]
    else: tmDayNames[tmWeekDayIndex(d)]
  of 'H': (if k == 1: $d.hour else: tmPad(d.hour, 2))
  of 'h':
    let h12 = (if d.hour mod 12 == 0: 12 else: d.hour mod 12)
    (if k == 1: $h12 else: tmPad(h12, 2))
  of 'm': (if k == 1: $d.minute else: tmPad(d.minute, 2))
  of 's': (if k == 1: $d.second else: tmPad(d.second, 2))
  of 't':
    let ampm = (if d.hour < 12: "AM" else: "PM")
    (if k == 1: ampm[0 .. 0] else: ampm)
  of 'f': tmPad(d.nanosecond, 9)[0 ..< k]
  of 'z': tmOffsetText(d.off, k)
  else: tok

proc tmFormat(d: TmDT, pattern: string, line: int): string =
  for t in tmTokenize(pattern, line):
    result.add(if t.isLit: t.text else: tmFormatToken(d, t.text))

# ---- parsing (every failure raises ValueError) --------------------------------------------------------------

proc tmParseFail(line: int, s: string, pos: int, what: string) {.noreturn.} =
  tmFail(line, "cannot parse '" & s & "': " & what & " at position " & $pos)

# reads between minN and maxN digits at `pos` and advances `pos`
proc tmDigits(s: string, pos: var int, minN, maxN: int, line: int): int =
  var n = 0
  while n < maxN and tmIsDigit(tmCharAt(s, pos)):
    result = result * 10 + (ord(s[pos]) - ord('0'))
    pos += 1
    n += 1
  if n < minN: tmParseFail(line, s, pos, "digit expected")

# case-insensitive match of one of `names` at `pos`; returns its index and advances `pos`
proc tmMatchName(s: string, pos: var int, names: openArray[string], line: int): int =
  result = -1
  for i in 0 ..< names.len:
    if result < 0 and cmpIgnoreCase(tmSlice(s, pos, pos + names[i].len), names[i]) == 0: result = i
  if result < 0: tmParseFail(line, s, pos, "name expected")
  pos += names[result].len

proc tmExpect(s: string, pos: var int, lit: string, line: int) =
  if tmSlice(s, pos, pos + lit.len) != lit: tmParseFail(line, s, pos, "'" & lit & "' expected")
  pos += lit.len

# Z, +hh, +hhmm or +hh:mm; returns seconds east of UTC
proc tmReadOffset(s: string, pos: var int, line: int): int =
  let c = tmCharAt(s, pos)
  if c == "Z" or c == "z":
    pos += 1
    return 0
  if c != "+" and c != "-": tmParseFail(line, s, pos, "UTC offset expected")
  pos += 1
  let hh = tmDigits(s, pos, 2, 2, line)
  var mm = 0
  if tmCharAt(s, pos) == ":":
    pos += 1
    mm = tmDigits(s, pos, 2, 2, line)
  elif tmIsDigit(tmCharAt(s, pos)):
    mm = tmDigits(s, pos, 2, 2, line)
  let total = hh * 3600 + mm * 60
  if c == "-": -total else: total

# validated construction from wall-clock fields; raises ValueError for an impossible date, time or offset
proc tmMake(year, month, monthday, hour, minute, second, nanos: int, z: TmZone, line: int): TmDT =
  if not tmValidDate(year, month, monthday):
    tmFail(line, "invalid date: " & tmPad(year, 4) & "-" & tmPad(month, 2) & "-" & tmPad(monthday, 2))
  if hour < 0 or hour > 23 or minute < 0 or minute > 59 or second < 0 or second > 59:
    tmFail(line, "invalid time of day: " & $hour & ":" & $minute & ":" & $second)
  if nanos < 0 or nanos > 999_999_999: tmFail(line, "invalid nanosecond: " & $nanos)
  if z.kind == 2 and (z.east <= -86400 or z.east >= 86400):
    tmFail(line, "invalid UTC offset: " & $z.east & " seconds")
  tmFromWall(year, month, monthday, hour, minute, second, nanos, z)

proc tmParse(s, pattern: string, z: TmZone, line: int): TmDT =
  var year = 1970
  var month = 1
  var monthday = 1
  var hour = 0
  var minute = 0
  var second = 0
  var nano = 0
  var zone = z
  var fixedOff = 0
  var hasOff = false
  var pm = -1
  var h12 = false
  var pos = 0
  for t in tmTokenize(pattern, line):
    if t.isLit:
      tmExpect(s, pos, t.text, line)
      continue
    let c = t.text[0]
    let k = t.text.len
    case c
    of 'y':
      if k == 2:
        let yy = tmDigits(s, pos, 2, 2, line)
        year = if yy < 70: 2000 + yy else: 1900 + yy
      elif k == 1: year = tmDigits(s, pos, 1, 9, line)
      else: year = tmDigits(s, pos, k, k, line)
    of 'M':
      if k == 1: month = tmDigits(s, pos, 1, 2, line)
      elif k == 2: month = tmDigits(s, pos, 2, 2, line)
      elif k == 3: month = tmMatchName(s, pos, tmMonthShort, line) + 1
      else: month = tmMatchName(s, pos, tmMonthNames, line) + 1
    of 'd':
      if k == 1: monthday = tmDigits(s, pos, 1, 2, line)
      elif k == 2: monthday = tmDigits(s, pos, 2, 2, line)
      elif k == 3: discard tmMatchName(s, pos, tmDayShort, line)
      else: discard tmMatchName(s, pos, tmDayNames, line)
    of 'H': hour = tmDigits(s, pos, k, 2, line)
    of 'h':
      hour = tmDigits(s, pos, k, 2, line)
      h12 = true
    of 'm': minute = tmDigits(s, pos, k, 2, line)
    of 's': second = tmDigits(s, pos, k, 2, line)
    of 't':
      if k == 1: pm = tmMatchName(s, pos, ["A", "P"], line)
      else: pm = tmMatchName(s, pos, ["AM", "PM"], line)
    of 'f': nano = tmDigits(s, pos, k, k, line) * tmPow10(9 - k)
    of 'z':
      fixedOff = tmReadOffset(s, pos, line)
      hasOff = true
    else: discard
  if pos != s.len: tmParseFail(line, s, pos, "unexpected trailing text")
  if h12 and pm >= 0: hour = hour mod 12 + 12 * pm
  if hasOff: zone = TmZone(kind: 2, east: fixedOff)
  tmMake(year, month, monthday, hour, minute, second, nano, zone, line)

# ISO 8601: 2024-03-05, 2024-03-05T14:30, 2024-03-05 14:30:15.25, 2024-03-05T14:30:00Z, ...+07:00
proc tmParseIso(text: string, z: TmZone, line: int): TmDT =
  let s = text.strip()
  var pos = 0
  var hour = 0
  var minute = 0
  var second = 0
  var nano = 0
  var zone = z
  let year = tmDigits(s, pos, 4, 4, line)
  tmExpect(s, pos, "-", line)
  let month = tmDigits(s, pos, 2, 2, line)
  tmExpect(s, pos, "-", line)
  let monthday = tmDigits(s, pos, 2, 2, line)
  if pos < s.len:
    let sep = tmCharAt(s, pos)
    if sep != "T" and sep != "t" and sep != " ": tmParseFail(line, s, pos, "'T' expected")
    pos += 1
    hour = tmDigits(s, pos, 2, 2, line)
    tmExpect(s, pos, ":", line)
    minute = tmDigits(s, pos, 2, 2, line)
    if tmCharAt(s, pos) == ":":
      pos += 1
      second = tmDigits(s, pos, 2, 2, line)
      if tmCharAt(s, pos) == ".":
        pos += 1
        let start = pos
        let v = tmDigits(s, pos, 1, 9, line)
        nano = v * tmPow10(9 - (pos - start))
    if pos < s.len:
      zone = TmZone(kind: 2, east: tmReadOffset(s, pos, line))
  if pos != s.len: tmParseFail(line, s, pos, "unexpected trailing text")
  tmMake(year, month, monthday, hour, minute, second, nano, zone, line)

# ---- printing hooks (called by valToStr in 05) --------------------------------------------------------------

# "" when `v` is not one of the native time objects
proc timeObjToStr(v: Val): string =
  if v.vObj.typ == tDateTime: tmIso(tmValDt(v))
  elif v.vObj.typ == tDuration: tmDurStr(tmValDur(v))
  elif v.vObj.typ == tTimeInterval: tmIntStr(tmValInt(v))
  elif v.vObj.typ == tTimezone: v.vObj.fields.items[0].val.vStr
  else: ""

# "" when `v` is not a Month or WeekDay (those print their full name)
proc timeEnumToStr(v: Val): string =
  if v.vEnumType == tMonth: tmMonthNames[v.vEnumOrd]
  elif v.vEnumType == tWeekDay: tmDayNames[v.vEnumOrd]
  else: ""

# ---- signatures (read by checkBuiltinCall in 09) ------------------------------------------------------------
# type codes: i int, f float, s string, b bool, dt DateTime, du Duration, ti TimeInterval, z Timezone,
# mo Month, wd WeekDay; return codes add "iso" (the isoWeek tuple)

type TmSig = object
  minArgs: int
  params: seq[string]
  ret: string

proc tmSig(minArgs: int, params: seq[string], ret: string): TmSig =
  TmSig(minArgs: minArgs, params: params, ret: ret)

proc tmSigOf(name: string): TmSig =
  case name
  of "now", "utcNow", "utc", "local": tmSig(0, @[], (if name in ["now", "utcNow"]: "dt" else: "z"))
  of "epochTime": tmSig(0, @[], "f")
  of "fixedZone": tmSig(1, @["i"], "z")
  of "initDateTime": tmSig(3, @["i", "mo", "i", "i", "i", "i", "i", "z"], "dt")
  of "initDuration": tmSig(0, @["i", "i", "i", "i", "i", "i", "i", "i"], "du")
  of "initTimeInterval": tmSig(0, @["i", "i", "i", "i", "i", "i", "i", "i", "i", "i"], "ti")
  of "fromUnix": tmSig(1, @["i", "z"], "dt")
  of "toUnix": tmSig(1, @["dt"], "i")
  of "inZone": tmSig(2, @["dt", "z"], "dt")
  of "toUtc", "toLocal": tmSig(1, @["dt"], "dt")
  of "isLeapYear": tmSig(1, @["i"], "b")
  of "getDaysInMonth": tmSig(2, @["mo", "i"], "i")
  of "getDaysInYear": tmSig(1, @["i"], "i")
  of "getDayOfWeek": tmSig(3, @["i", "mo", "i"], "wd")
  of "getDayOfYear": tmSig(3, @["i", "mo", "i"], "i")
  of "isoWeek": tmSig(1, @["dt"], "iso")
  of "monthNumber": tmSig(1, @["mo"], "i")
  of "toMonth": tmSig(1, @["i"], "mo")
  of "isNegative": tmSig(1, @["du"], "b")
  of "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds",
     "inNanoseconds": tmSig(1, @["du"], "i")
  of "format": tmSig(2, @["dt", "s"], "s")
  of "parse": tmSig(2, @["s", "s", "z"], "dt")
  of "parseIso": tmSig(1, @["s", "z"], "dt")
  else: tmSig(-1, @[], "")

proc tmCodeType(code: string): NType =
  case code
  of "i": tInt
  of "f": tFloat
  of "s": tStr
  of "b": tBool
  of "dt": tDateTime
  of "du": tDuration
  of "ti": tTimeInterval
  of "z": tTimezone
  of "mo": tMonth
  of "wd": tWeekDay
  of "iso": NType(kind: tkTuple, tupFields: @[("year", tInt), ("week", tInt)])
  else: tVoid

# `t` is the checked type of an argument
proc tmTypeFits(code: string, t: NType): bool =
  let want = tmCodeType(code)
  if want.kind in {tkInt, tkFloat, tkStr, tkBool}: t.kind == want.kind
  else: t == want

proc tmIsTimeType(t: NType): bool =
  t == tDateTime or t == tDuration or t == tTimeInterval

# result type of the internal operator builtins; nil when the operand types do not fit
proc tmOpResult(fn: string, a, b: NType): NType =
  let isCmp = fn == "timeLt" or fn == "timeLe" or fn == "timeEq"
  case fn
  of "timeNeg":
    if a == tDuration or a == tTimeInterval: return a
  of "timeAdd":
    if a == tDateTime and (b == tDuration or b == tTimeInterval): return tDateTime
    if a == tDuration and b == tDateTime: return tDateTime
    if a == tDuration and b == tDuration: return tDuration
    if a == tTimeInterval and b == tTimeInterval: return tTimeInterval
  of "timeSub":
    if a == tDateTime and (b == tDuration or b == tTimeInterval): return tDateTime
    if a == tDateTime and b == tDateTime: return tDuration
    if a == tDuration and b == tDuration: return tDuration
    if a == tTimeInterval and b == tTimeInterval: return tTimeInterval
  of "timeMul":
    if a == tDuration and b.kind == tkInt: return tDuration
    if a.kind == tkInt and b == tDuration: return tDuration
  else:
    if isCmp and ((a == tDateTime and b == tDateTime) or (a == tDuration and b == tDuration)): return tBool
  nil

# which internal builtin an operator on time values becomes: (builtin, swap the operands, negate the result);
# the name is "" when the operands are not time values
proc timeOpPlan(op: string, a, b: NType): (string, bool, bool, NType) =
  if not (tmIsTimeType(a) or tmIsTimeType(b)): return ("", false, false, nil)
  var fn = ""
  var swap = false
  var neg = false
  case op
  of "+": fn = "timeAdd"
  of "-": fn = "timeSub"
  of "*": fn = "timeMul"
  of "<": fn = "timeLt"
  of "<=": fn = "timeLe"
  of ">":
    fn = "timeLt"
    swap = true
  of ">=":
    fn = "timeLe"
    swap = true
  of "==": fn = "timeEq"
  of "!=":
    fn = "timeEq"
    neg = true
  else: return ("", false, false, nil)
  let res = (if swap: tmOpResult(fn, b, a) else: tmOpResult(fn, a, b))
  if res.isNil: return ("", false, false, nil)
  (fn, swap, neg, (if neg: tBool else: res))

# ---- runtime ------------------------------------------------------------------------------------------------

proc tmArgZone(a: seq[Val], i: int): TmZone =
  if a.len > i: tmReadZone(a[i]) else: TmZone(kind: 0, east: 0)

proc evalTimeBuiltin(name: string, a: seq[Val], line: int): Val =
  case name
  of "now":
    let t = getTime()
    return tmDtVal(tmFromInstant(int(t.toUnix), t.nanosecond, TmZone(kind: 1, east: 0)))
  of "utcNow":
    let t = getTime()
    return tmDtVal(tmFromInstant(int(t.toUnix), t.nanosecond, TmZone(kind: 0, east: 0)))
  of "epochTime":
    return Val(kind: vkFloat, vFloat: epochTime())
  of "utc": return tmZoneVal(TmZone(kind: 0, east: 0))
  of "local": return tmZoneVal(TmZone(kind: 1, east: 0))
  of "fixedZone":
    if a[0].vInt <= -86400 or a[0].vInt >= 86400: tmFail(line, "invalid UTC offset: " & $a[0].vInt & " seconds")
    return tmZoneVal(TmZone(kind: 2, east: a[0].vInt))
  of "initDateTime":
    let nano = (if a.len > 6: a[6].vInt else: 0)
    let hour = (if a.len > 3: a[3].vInt else: 0)
    let minute = (if a.len > 4: a[4].vInt else: 0)
    let second = (if a.len > 5: a[5].vInt else: 0)
    return tmDtVal(tmMake(a[2].vInt, a[1].vEnumOrd + 1, a[0].vInt, hour, minute, second, nano, tmArgZone(a, 7), line))
  of "initDuration":
    var v: array[8, int]
    for i in 0 ..< a.len: v[i] = a[i].vInt
    # nanoseconds, microseconds, milliseconds, seconds, minutes, hours, days, weeks
    return tmDurVal(tmDur(v[3] + v[4] * 60 + v[5] * 3600 + v[6] * 86400 + v[7] * 604800,
                          v[2] * 1_000_000 + v[1] * 1000 + v[0]))
  of "initTimeInterval":
    var v: array[10, int]
    for i in 0 ..< a.len: v[i] = a[i].vInt
    return tmIntVal(TmInt(nanoseconds: v[0], microseconds: v[1], milliseconds: v[2], seconds: v[3], minutes: v[4],
                          hours: v[5], days: v[6], weeks: v[7], months: v[8], years: v[9]))
  of "fromUnix":
    return tmDtVal(tmFromInstant(a[0].vInt, 0, tmArgZone(a, 1)))
  of "toUnix":
    return tmI(tmUnix(tmValDt(a[0])))
  of "inZone":
    let d = tmValDt(a[0])
    return tmDtVal(tmFromInstant(tmUnix(d), d.nanosecond, tmReadZone(a[1])))
  of "toUtc", "toLocal":
    let d = tmValDt(a[0])
    return tmDtVal(tmFromInstant(tmUnix(d), d.nanosecond, TmZone(kind: (if name == "toUtc": 0 else: 1), east: 0)))
  of "isLeapYear": return tmB(tmIsLeap(a[0].vInt))
  of "getDaysInMonth": return tmI(tmDaysInMonth(a[1].vInt, a[0].vEnumOrd + 1))
  of "getDaysInYear": return tmI(if tmIsLeap(a[0].vInt): 366 else: 365)
  of "getDayOfWeek", "getDayOfYear":
    let y = a[2].vInt
    let m = a[1].vEnumOrd + 1
    let day = a[0].vInt
    if not tmValidDate(y, m, day): tmFail(line, "invalid date: " & tmPad(y, 4) & "-" & tmPad(m, 2) & "-" & tmPad(day, 2))
    let z = tmDaysFromCivil(y, m, day)
    if name == "getDayOfWeek":
      return Val(kind: vkEnum, vEnumOrd: tmFloorMod(z + 3, 7), vEnumType: tWeekDay)
    return tmI(z - tmDaysFromCivil(y, 1, 1) + 1)
  of "isoWeek":
    let d = tmValDt(a[0])
    let thursday = tmDaysFromCivil(d.year, d.month, d.monthday) + 3 - tmWeekDayIndex(d)
    let (iy, _, _) = tmCivilFromDays(thursday)
    let wk = (thursday - tmDaysFromCivil(iy, 1, 1)) div 7 + 1
    return Val(kind: vkTuple, vTup: TupRef(fields: @[("year", tmI(iy)), ("week", tmI(wk))]))
  of "monthNumber": return tmI(a[0].vEnumOrd + 1)
  of "toMonth":
    if a[0].vInt < 1 or a[0].vInt > 12: tmFail(line, "invalid month: " & $a[0].vInt)
    return Val(kind: vkEnum, vEnumOrd: a[0].vInt - 1, vEnumType: tMonth)
  of "isNegative": return tmB(tmValDur(a[0]).secs < 0)
  of "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds":
    return tmI(tmDurIn(tmValDur(a[0]), name))
  of "format":
    return tmS(tmFormat(tmValDt(a[0]), a[1].vStr, line))
  of "parse":
    return tmDtVal(tmParse(a[0].vStr, a[1].vStr, tmArgZone(a, 2), line))
  of "parseIso":
    return tmDtVal(tmParseIso(a[0].vStr, tmArgZone(a, 1), line))
  # ---- operators lowered by the type checker ----
  of "timeNeg":
    if a[0].vObj.typ == tDuration:
      let d = tmValDur(a[0])
      return tmDurVal(tmDur(-d.secs, -d.nanos))
    let t = tmValInt(a[0])
    return tmIntVal(TmInt(nanoseconds: -t.nanoseconds, microseconds: -t.microseconds, milliseconds: -t.milliseconds,
                          seconds: -t.seconds, minutes: -t.minutes, hours: -t.hours, days: -t.days, weeks: -t.weeks,
                          months: -t.months, years: -t.years))
  of "timeAdd", "timeSub":
    let sign = (if name == "timeAdd": 1 else: -1)
    let lty = a[0].vObj.typ
    let rty = a[1].vObj.typ
    if lty == tDateTime and rty == tDuration:
      let du = tmValDur(a[1])
      return tmDtVal(tmAddDur(tmValDt(a[0]), tmDur(sign * du.secs, sign * du.nanos)))
    if lty == tDateTime and rty == tTimeInterval:
      return tmDtVal(tmAddInterval(tmValDt(a[0]), tmValInt(a[1]), sign))
    if lty == tDuration and rty == tDateTime:
      let du = tmValDur(a[0])
      return tmDtVal(tmAddDur(tmValDt(a[1]), du))
    if lty == tDateTime and rty == tDateTime:
      let x = tmValDt(a[0])
      let y = tmValDt(a[1])
      return tmDurVal(tmDur(tmUnix(x) - tmUnix(y), x.nanosecond - y.nanosecond))
    if lty == tDuration:
      let x = tmValDur(a[0])
      let y = tmValDur(a[1])
      return tmDurVal(tmDur(x.secs + sign * y.secs, x.nanos + sign * y.nanos))
    let x = tmValInt(a[0])
    let y = tmValInt(a[1])
    return tmIntVal(TmInt(nanoseconds: x.nanoseconds + sign * y.nanoseconds,
                          microseconds: x.microseconds + sign * y.microseconds,
                          milliseconds: x.milliseconds + sign * y.milliseconds, seconds: x.seconds + sign * y.seconds,
                          minutes: x.minutes + sign * y.minutes, hours: x.hours + sign * y.hours,
                          days: x.days + sign * y.days, weeks: x.weeks + sign * y.weeks,
                          months: x.months + sign * y.months, years: x.years + sign * y.years))
  of "timeMul":
    let du = (if a[0].kind == vkInt: tmValDur(a[1]) else: tmValDur(a[0]))
    let n = (if a[0].kind == vkInt: a[0].vInt else: a[1].vInt)
    return tmDurVal(tmDur(du.secs * n, du.nanos * n))
  of "timeLt", "timeLe", "timeEq":
    var c = 0
    if a[0].vObj.typ == tDateTime:
      c = tmCmpDt(tmValDt(a[0]), tmValDt(a[1]))
    else:
      let x = tmValDur(a[0])
      let y = tmValDur(a[1])
      c = (if x.secs != y.secs: (if x.secs < y.secs: -1 else: 1)
           elif x.nanos != y.nanos: (if x.nanos < y.nanos: -1 else: 1) else: 0)
    return tmB(if name == "timeLt": c < 0 elif name == "timeLe": c <= 0 else: c == 0)
  else:
    return Val(kind: vkVoid)
