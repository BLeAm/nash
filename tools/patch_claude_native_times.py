#!/usr/bin/env python3
"""
Patch claude-native-times: native date/time support (DateTime, Duration, TimeInterval, Timezone, Month, WeekDay,
34 builtins, operators), tests n170-n176, manual and ARCHITECTURE.md (R8). Replaces the rejected `.nash` library idea.
Run from the repository root:  python3 tools/patch_claude_native_times.py --dry-run   then without the flag.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_engine import Patch

p = Patch("claude-native-times",
          title="native DateTime/Duration/TimeInterval/Timezone + builtins and operators",
          requires=[])

# base commit seen by the author: not given (the pack code_1.txt has no hash header); ARCHITECTURE.md revision 28 (2026-11-30); anchors re-based on the current 16_runner_docs, 24_repl_loop, ARCHITECTURE.md

p.new_file("src/04b_times.nim", "native date/time core",
'# ==============================================================================\n# 4b. Date and time (native): DateTime, Duration, TimeInterval, Timezone, Month, WeekDay\n# ==============================================================================\n# NOTE(design): the values are ordinary object/enum Vals (no new TypeKind/ValKind, R9): DateTime, Duration,\n# TimeInterval and Timezone are `tkObject` types with a FIXED field layout (read by index below), Month and\n# WeekDay are `tkEnum` types. The types are registered in newTypeChecker (08); the builtins are typed in 09 and\n# run in 13 through tmSigOf / evalTimeBuiltin; the operators + - * < <= == > >= != are lowered in 10 to the\n# internal builtins timeAdd/timeSub/timeMul/timeNeg/timeLt/timeLe/timeEq (like the set operators).\n# Calendar arithmetic is done here (proleptic Gregorian, any int year); Nim\'s std/times is used only for the clock\n# and for the UTC offset (with DST) of the machine\'s local zone at an instant.\n\nconst\n  tmMonthNames = ["January", "February", "March", "April", "May", "June", "July", "August", "September",\n                  "October", "November", "December"]\n  tmMonthShort = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]\n  tmDayNames = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]\n  tmDayShort = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]\n  tmMonthLen = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]\n  tmOpNames = ["timeAdd", "timeSub", "timeMul", "timeNeg", "timeLt", "timeLe", "timeEq"]\n\nlet\n  tMonth = NType(kind: tkEnum, enumName: "Month", enumMembers: @["mJan", "mFeb", "mMar", "mApr", "mMay", "mJun",\n                                                                 "mJul", "mAug", "mSep", "mOct", "mNov", "mDec"])\n  tWeekDay = NType(kind: tkEnum, enumName: "WeekDay", enumMembers: @["dMon", "dTue", "dWed", "dThu", "dFri",\n                                                                     "dSat", "dSun"])\n  tTimezone = NType(kind: tkObject, objName: "Timezone", objFields: @[\n    ObjectFieldDef(name: "name", typ: tStr), ObjectFieldDef(name: "kind", typ: tInt),\n    ObjectFieldDef(name: "east", typ: tInt)])\n  tDateTime = NType(kind: tkObject, objName: "DateTime", objFields: @[\n    ObjectFieldDef(name: "year", typ: tInt), ObjectFieldDef(name: "month", typ: tMonth),\n    ObjectFieldDef(name: "monthday", typ: tInt), ObjectFieldDef(name: "hour", typ: tInt),\n    ObjectFieldDef(name: "minute", typ: tInt), ObjectFieldDef(name: "second", typ: tInt),\n    ObjectFieldDef(name: "nanosecond", typ: tInt), ObjectFieldDef(name: "weekday", typ: tWeekDay),\n    ObjectFieldDef(name: "yearday", typ: tInt), ObjectFieldDef(name: "isDst", typ: tBool),\n    ObjectFieldDef(name: "utcOffset", typ: tInt), ObjectFieldDef(name: "zone", typ: tTimezone)])\n  tDuration = NType(kind: tkObject, objName: "Duration", objFields: @[\n    ObjectFieldDef(name: "secs", typ: tInt), ObjectFieldDef(name: "nanos", typ: tInt)])\n  tTimeInterval = NType(kind: tkObject, objName: "TimeInterval", objFields: @[\n    ObjectFieldDef(name: "nanoseconds", typ: tInt), ObjectFieldDef(name: "microseconds", typ: tInt),\n    ObjectFieldDef(name: "milliseconds", typ: tInt), ObjectFieldDef(name: "seconds", typ: tInt),\n    ObjectFieldDef(name: "minutes", typ: tInt), ObjectFieldDef(name: "hours", typ: tInt),\n    ObjectFieldDef(name: "days", typ: tInt), ObjectFieldDef(name: "weeks", typ: tInt),\n    ObjectFieldDef(name: "months", typ: tInt), ObjectFieldDef(name: "years", typ: tInt)])\n\ntype\n  TmZone = object\n    kind: int          # 0 = UTC, 1 = the machine\'s local zone, 2 = fixed offset\n    east: int          # seconds east of UTC (kind 2 only)\n  TmDT = object\n    year, month, monthday, hour, minute, second, nanosecond: int\n    off: int           # UTC offset in seconds, EAST of UTC (the DateTime field utcOffset has Nim\'s sign: west)\n    dst: bool\n    zone: TmZone\n  TmDur = object\n    secs, nanos: int   # 0 <= nanos < 1_000_000_000, the sign lives in secs\n  TmInt = object      # TimeInterval\n    nanoseconds, microseconds, milliseconds, seconds, minutes, hours, days, weeks, months, years: int\n\n# ---- small helpers ------------------------------------------------------------------------------------------\n\nproc tmI(n: int): Val = Val(kind: vkInt, vInt: n)\nproc tmS(s: string): Val = Val(kind: vkStr, vStr: s)\nproc tmB(b: bool): Val = Val(kind: vkBool, vBool: b)\n\nproc tmFail(line: int, msg: string) {.noreturn.} =\n  rfail(msg, line, "ValueError")\n\n# floor division for a positive divisor (div truncates towards zero)\nproc tmFloorDiv(a, b: int): int =\n  if a >= 0: a div b else: -((-a + b - 1) div b)\n\nproc tmFloorMod(a, b: int): int = a - tmFloorDiv(a, b) * b\n\nproc tmPad(n: int, width: int): string =\n  let neg = n < 0\n  let sign = if neg: "-" else: ""\n  var s = $(if neg: -n else: n)\n  while s.len < width: s = "0" & s\n  sign & s\n\nproc tmPow10(n: int): int =\n  result = 1\n  for i in 0 ..< n: result = result * 10\n\nproc tmCharAt(s: string, i: int): string =\n  if i >= 0 and i < s.len: $s[i] else: ""\n\nproc tmIsDigit(c: string): bool = c.len == 1 and c[0] in {\'0\' .. \'9\'}\n\n# s[lo ..< hi] clamped to the string (Nim raises on out-of-range slices)\nproc tmSlice(s: string, lo, hi: int): string =\n  let a = max(0, lo)\n  let b = min(s.len, hi)\n  if a >= b: "" else: s[a ..< b]\n\nproc tmPlural(n: int, name: string): string =\n  if n == 1: "1 " & name else: $n & " " & name\n\nproc tmIsLeap(year: int): bool =\n  (year mod 4 == 0 and year mod 100 != 0) or year mod 400 == 0\n\nproc tmDaysInMonth(year, month: int): int =\n  if month == 2 and tmIsLeap(year): 29 else: tmMonthLen[month - 1]\n\nproc tmValidDate(year, month, day: int): bool =\n  month >= 1 and month <= 12 and day >= 1 and day <= tmDaysInMonth(year, month)\n\n# days since 1970-01-01 of a calendar date (Howard Hinnant\'s days_from_civil)\nproc tmDaysFromCivil(year, month, day: int): int =\n  let y = if month <= 2: year - 1 else: year\n  let era = tmFloorDiv(y, 400)\n  let yoe = y - era * 400\n  let mp = if month > 2: month - 3 else: month + 9\n  let doy = (153 * mp + 2) div 5 + day - 1\n  let doe = yoe * 365 + yoe div 4 - yoe div 100 + doy\n  era * 146097 + doe - 719468\n\nproc tmCivilFromDays(z: int): (int, int, int) =\n  let z2 = z + 719468\n  let era = tmFloorDiv(z2, 146097)\n  let doe = z2 - era * 146097\n  let yoe = (doe - doe div 1460 + doe div 36524 - doe div 146096) div 365\n  let doy = doe - (365 * yoe + yoe div 4 - yoe div 100)\n  let mp = (5 * doy + 2) div 153\n  let dd = doy - (153 * mp + 2) div 5 + 1\n  let mm = if mp < 10: mp + 3 else: mp - 9\n  (yoe + era * 400 + (if mm <= 2: 1 else: 0), mm, dd)\n\n# ---- zones and instants -------------------------------------------------------------------------------------\n\n# UTC offset (seconds EAST) and DST flag of the machine\'s local zone at an instant\nproc tmLocalOffset(secs: int): (int, bool) =\n  try:\n    let d = local(fromUnix(int64(secs)))\n    result = (-d.utcOffset, d.isDst)\n  except Exception:\n    result = (0, false)\n\nproc tmOffsetText(off: int, k: int): string =\n  let sign = if off < 0: "-" else: "+"\n  let a = if off < 0: -off else: off\n  let hh = a div 3600\n  let mm = (a mod 3600) div 60\n  if k == 1: return sign & $hh\n  if k == 2: return sign & tmPad(hh, 2)\n  sign & tmPad(hh, 2) & ":" & tmPad(mm, 2)\n\nproc tmZoneName(z: TmZone): string =\n  case z.kind\n  of 0: "UTC"\n  of 1: "Local"\n  else: tmOffsetText(z.east, 3)\n\nproc tmZoneVal(z: TmZone): Val =\n  var fm = initFieldMap(3)\n  fm["name"] = tmS(tmZoneName(z))\n  fm["kind"] = tmI(z.kind)\n  fm["east"] = tmI(z.east)\n  Val(kind: vkObject, vObj: ObjRef(typ: tTimezone, fields: fm))\n\nproc tmReadZone(v: Val): TmZone =\n  TmZone(kind: v.vObj.fields.items[1].val.vInt, east: v.vObj.fields.items[2].val.vInt)\n\n# the DateTime that denotes the instant `secs` (+ `nanos`) shown in zone `z`\nproc tmFromInstant(secs, nanos: int, z: TmZone): TmDT =\n  var off = 0\n  var dst = false\n  case z.kind\n  of 0: discard\n  of 2: off = z.east\n  else: (off, dst) = tmLocalOffset(secs)\n  let shifted = secs + off\n  let days = tmFloorDiv(shifted, 86400)\n  let sod = shifted - days * 86400\n  let (y, m, d) = tmCivilFromDays(days)\n  TmDT(year: y, month: m, monthday: d, hour: sod div 3600, minute: (sod mod 3600) div 60, second: sod mod 60,\n       nanosecond: nanos, off: off, dst: dst, zone: z)\n\n# instant (unix seconds) of a wall-clock time in zone `z`; local gaps/overlaps use the offset after the change\nproc tmWallToUnix(wallAsUtc: int, z: TmZone): int =\n  case z.kind\n  of 0: wallAsUtc\n  of 2: wallAsUtc - z.east\n  else:\n    let (o1, _) = tmLocalOffset(wallAsUtc)\n    let (o2, _) = tmLocalOffset(wallAsUtc - o1)\n    wallAsUtc - o2\n\nproc tmFromWall(year, month, monthday, hour, minute, second, nanos: int, z: TmZone): TmDT =\n  let wall = tmDaysFromCivil(year, month, monthday) * 86400 + hour * 3600 + minute * 60 + second\n  tmFromInstant(tmWallToUnix(wall, z), nanos, z)\n\nproc tmUnix(d: TmDT): int =\n  tmDaysFromCivil(d.year, d.month, d.monthday) * 86400 + d.hour * 3600 + d.minute * 60 + d.second - d.off\n\nproc tmWeekDayIndex(d: TmDT): int = tmFloorMod(tmDaysFromCivil(d.year, d.month, d.monthday) + 3, 7)\n\nproc tmYearDay(d: TmDT): int =\n  tmDaysFromCivil(d.year, d.month, d.monthday) - tmDaysFromCivil(d.year, 1, 1) + 1\n\n# ---- Val <-> record conversion (the field order is the declaration order of tDateTime & co) ----------------\n\nproc tmDtVal(d: TmDT): Val =\n  var fm = initFieldMap(12)\n  fm["year"] = tmI(d.year)\n  fm["month"] = Val(kind: vkEnum, vEnumOrd: d.month - 1, vEnumType: tMonth)\n  fm["monthday"] = tmI(d.monthday)\n  fm["hour"] = tmI(d.hour)\n  fm["minute"] = tmI(d.minute)\n  fm["second"] = tmI(d.second)\n  fm["nanosecond"] = tmI(d.nanosecond)\n  fm["weekday"] = Val(kind: vkEnum, vEnumOrd: tmWeekDayIndex(d), vEnumType: tWeekDay)\n  fm["yearday"] = tmI(tmYearDay(d))\n  fm["isDst"] = tmB(d.dst)\n  fm["utcOffset"] = tmI(-d.off)\n  fm["zone"] = tmZoneVal(d.zone)\n  Val(kind: vkObject, vObj: ObjRef(typ: tDateTime, fields: fm))\n\nproc tmValDt(v: Val): TmDT =\n  let it = v.vObj.fields.items\n  TmDT(year: it[0].val.vInt, month: it[1].val.vEnumOrd + 1, monthday: it[2].val.vInt, hour: it[3].val.vInt,\n       minute: it[4].val.vInt, second: it[5].val.vInt, nanosecond: it[6].val.vInt, off: -it[10].val.vInt,\n       dst: it[9].val.vBool, zone: tmReadZone(it[11].val))\n\nproc tmDurVal(d: TmDur): Val =\n  var fm = initFieldMap(2)\n  fm["secs"] = tmI(d.secs)\n  fm["nanos"] = tmI(d.nanos)\n  Val(kind: vkObject, vObj: ObjRef(typ: tDuration, fields: fm))\n\nproc tmValDur(v: Val): TmDur =\n  TmDur(secs: v.vObj.fields.items[0].val.vInt, nanos: v.vObj.fields.items[1].val.vInt)\n\nproc tmIntVal(t: TmInt): Val =\n  var fm = initFieldMap(10)\n  fm["nanoseconds"] = tmI(t.nanoseconds)\n  fm["microseconds"] = tmI(t.microseconds)\n  fm["milliseconds"] = tmI(t.milliseconds)\n  fm["seconds"] = tmI(t.seconds)\n  fm["minutes"] = tmI(t.minutes)\n  fm["hours"] = tmI(t.hours)\n  fm["days"] = tmI(t.days)\n  fm["weeks"] = tmI(t.weeks)\n  fm["months"] = tmI(t.months)\n  fm["years"] = tmI(t.years)\n  Val(kind: vkObject, vObj: ObjRef(typ: tTimeInterval, fields: fm))\n\nproc tmValInt(v: Val): TmInt =\n  let it = v.vObj.fields.items\n  TmInt(nanoseconds: it[0].val.vInt, microseconds: it[1].val.vInt, milliseconds: it[2].val.vInt,\n        seconds: it[3].val.vInt, minutes: it[4].val.vInt, hours: it[5].val.vInt, days: it[6].val.vInt,\n        weeks: it[7].val.vInt, months: it[8].val.vInt, years: it[9].val.vInt)\n\n# ---- Duration -----------------------------------------------------------------------------------------------\n\nproc tmDur(secs, nanos: int): TmDur =\n  let carry = tmFloorDiv(nanos, 1_000_000_000)\n  TmDur(secs: secs + carry, nanos: nanos - carry * 1_000_000_000)\n\nproc tmDurMag(d: TmDur): TmDur =\n  if d.secs < 0: tmDur(-d.secs, -d.nanos) else: d\n\n# the in* accessors truncate towards zero: -1.5 s is -1 second and -1500 milliseconds\nproc tmDurIn(d: TmDur, unit: string): int =\n  let m = tmDurMag(d)\n  var v = 0\n  case unit\n  of "inNanoseconds": v = m.secs * 1_000_000_000 + m.nanos\n  of "inMicroseconds": v = m.secs * 1_000_000 + m.nanos div 1000\n  of "inMilliseconds": v = m.secs * 1000 + m.nanos div 1_000_000\n  of "inSeconds": v = m.secs\n  of "inMinutes": v = m.secs div 60\n  of "inHours": v = m.secs div 3600\n  of "inDays": v = m.secs div 86400\n  else: v = m.secs div 604800\n  if d.secs < 0: -v else: v\n\nproc tmJoinParts(parts: seq[string]): string =\n  for i in 0 ..< parts.len:\n    if i > 0: result.add(if i == parts.len - 1: " and " else: ", ")\n    result.add(parts[i])\n\n# "1 week, 2 days and 3 hours"; zero is "0 nanoseconds"; a negative duration gets a leading "-"\nproc tmDurStr(d: TmDur): string =\n  if d.secs == 0 and d.nanos == 0: return "0 nanoseconds"\n  let m = tmDurMag(d)\n  var rest = m.secs\n  let w = rest div 604800\n  rest -= w * 604800\n  let dy = rest div 86400\n  rest -= dy * 86400\n  let h = rest div 3600\n  rest -= h * 3600\n  let mi = rest div 60\n  let sc = rest - mi * 60\n  var parts: seq[string]\n  if w > 0: parts.add(tmPlural(w, "week"))\n  if dy > 0: parts.add(tmPlural(dy, "day"))\n  if h > 0: parts.add(tmPlural(h, "hour"))\n  if mi > 0: parts.add(tmPlural(mi, "minute"))\n  if sc > 0: parts.add(tmPlural(sc, "second"))\n  if m.nanos div 1_000_000 > 0: parts.add(tmPlural(m.nanos div 1_000_000, "millisecond"))\n  if (m.nanos div 1000) mod 1000 > 0: parts.add(tmPlural((m.nanos div 1000) mod 1000, "microsecond"))\n  if m.nanos mod 1000 > 0: parts.add(tmPlural(m.nanos mod 1000, "nanosecond"))\n  (if d.secs < 0: "-" else: "") & tmJoinParts(parts)\n\nproc tmIntStr(t: TmInt): string =\n  var parts: seq[string]\n  let names = ["year", "month", "week", "day", "hour", "minute", "second", "millisecond", "microsecond", "nanosecond"]\n  let vals = [t.years, t.months, t.weeks, t.days, t.hours, t.minutes, t.seconds, t.milliseconds, t.microseconds,\n              t.nanoseconds]\n  for i in 0 ..< names.len:\n    if vals[i] != 0: parts.add(tmPlural(vals[i], names[i]))\n  if parts.len == 0: "0 nanoseconds" else: tmJoinParts(parts)\n\n# ---- DateTime arithmetic ------------------------------------------------------------------------------------\n\nproc tmAddDur(d: TmDT, du: TmDur): TmDT =\n  var s = tmUnix(d) + du.secs\n  var n = d.nanosecond + du.nanos\n  if n >= 1_000_000_000:\n    s += 1\n    n -= 1_000_000_000\n  tmFromInstant(s, n, d.zone)\n\n# years/months move the calendar date (the day is clamped to the month), days/weeks move the date keeping the\n# wall-clock time, the rest is an exact duration\nproc tmAddInterval(d: TmDT, t: TmInt, sign: int): TmDT =\n  let total = d.year * 12 + (d.month - 1) + sign * (t.years * 12 + t.months)\n  let y = tmFloorDiv(total, 12)\n  let m = tmFloorMod(total, 12) + 1\n  let day = min(d.monthday, tmDaysInMonth(y, m))\n  let (yy, mm, dd) = tmCivilFromDays(tmDaysFromCivil(y, m, day) + sign * (t.weeks * 7 + t.days))\n  let base = tmFromWall(yy, mm, dd, d.hour, d.minute, d.second, d.nanosecond, d.zone)\n  let exact = tmDur(sign * (t.hours * 3600 + t.minutes * 60 + t.seconds),\n                    sign * (t.milliseconds * 1_000_000 + t.microseconds * 1000 + t.nanoseconds))\n  tmAddDur(base, exact)\n\nproc tmCmpDt(a, b: TmDT): int =\n  let ua = tmUnix(a)\n  let ub = tmUnix(b)\n  if ua != ub: (if ua < ub: -1 else: 1)\n  elif a.nanosecond != b.nanosecond: (if a.nanosecond < b.nanosecond: -1 else: 1)\n  else: 0\n\n# ---- formatting ---------------------------------------------------------------------------------------------\n\n# ISO 8601: 2024-03-05T14:30:00+07:00, "Z" for a zero offset, a fraction (trailing zeros dropped) when nonzero\nproc tmIso(d: TmDT): string =\n  result = tmPad(d.year, 4) & "-" & tmPad(d.month, 2) & "-" & tmPad(d.monthday, 2) & "T" &\n           tmPad(d.hour, 2) & ":" & tmPad(d.minute, 2) & ":" & tmPad(d.second, 2)\n  if d.nanosecond != 0:\n    var frac = tmPad(d.nanosecond, 9)\n    while frac.len > 1 and frac[^1] == \'0\': frac.setLen(frac.len - 1)\n    result.add("." & frac)\n  result.add(if d.off == 0: "Z" else: tmOffsetText(d.off, 3))\n\ntype TmTok = object\n  isLit: bool\n  text: string\n\nproc tmMaxRun(c: char): int =\n  case c\n  of \'y\', \'M\', \'d\': 4\n  of \'f\': 9\n  of \'z\': 3\n  else: 2\n\n# splits a format pattern into literal pieces and token runs (\'...\' quotes literal text, \'\' is a quote)\nproc tmTokenize(pattern: string, line: int): seq[TmTok] =\n  var lit = ""\n  var i = 0\n  while i < pattern.len:\n    let c = pattern[i]\n    if c == \'\\\'\':\n      if i + 1 < pattern.len and pattern[i + 1] == \'\\\'\':\n        lit.add(\'\\\'\')\n        i += 2\n      else:\n        i += 1\n        var closed = false\n        while i < pattern.len and not closed:\n          if pattern[i] == \'\\\'\':\n            if i + 1 < pattern.len and pattern[i + 1] == \'\\\'\':\n              lit.add(\'\\\'\')\n              i += 1\n            else:\n              closed = true\n          else:\n            lit.add(pattern[i])\n          i += 1\n        if not closed: tmFail(line, "unterminated quote in time format: " & pattern)\n    elif c in {\'y\', \'M\', \'d\', \'H\', \'h\', \'m\', \'s\', \'t\', \'f\', \'z\'}:\n      if lit.len > 0:\n        result.add(TmTok(isLit: true, text: lit))\n        lit = ""\n      var j = i\n      while j < pattern.len and pattern[j] == c: j += 1\n      var left = j - i\n      let mx = tmMaxRun(c)\n      while left > 0:\n        let k = min(left, mx)\n        result.add(TmTok(isLit: false, text: repeat(c, k)))\n        left -= k\n      i = j\n    else:\n      lit.add(c)\n      i += 1\n  if lit.len > 0: result.add(TmTok(isLit: true, text: lit))\n\nproc tmFormatToken(d: TmDT, tok: string): string =\n  let c = tok[0]\n  let k = tok.len\n  case c\n  of \'y\': (if k == 2: tmPad(tmFloorMod(d.year, 100), 2) else: tmPad(d.year, k))\n  of \'M\':\n    if k == 1: $d.month\n    elif k == 2: tmPad(d.month, 2)\n    elif k == 3: tmMonthShort[d.month - 1]\n    else: tmMonthNames[d.month - 1]\n  of \'d\':\n    if k == 1: $d.monthday\n    elif k == 2: tmPad(d.monthday, 2)\n    elif k == 3: tmDayShort[tmWeekDayIndex(d)]\n    else: tmDayNames[tmWeekDayIndex(d)]\n  of \'H\': (if k == 1: $d.hour else: tmPad(d.hour, 2))\n  of \'h\':\n    let h12 = (if d.hour mod 12 == 0: 12 else: d.hour mod 12)\n    (if k == 1: $h12 else: tmPad(h12, 2))\n  of \'m\': (if k == 1: $d.minute else: tmPad(d.minute, 2))\n  of \'s\': (if k == 1: $d.second else: tmPad(d.second, 2))\n  of \'t\':\n    let ampm = (if d.hour < 12: "AM" else: "PM")\n    (if k == 1: ampm[0 .. 0] else: ampm)\n  of \'f\': tmPad(d.nanosecond, 9)[0 ..< k]\n  of \'z\': tmOffsetText(d.off, k)\n  else: tok\n\nproc tmFormat(d: TmDT, pattern: string, line: int): string =\n  for t in tmTokenize(pattern, line):\n    result.add(if t.isLit: t.text else: tmFormatToken(d, t.text))\n\n# ---- parsing (every failure raises ValueError) --------------------------------------------------------------\n\nproc tmParseFail(line: int, s: string, pos: int, what: string) {.noreturn.} =\n  tmFail(line, "cannot parse \'" & s & "\': " & what & " at position " & $pos)\n\n# reads between minN and maxN digits at `pos` and advances `pos`\nproc tmDigits(s: string, pos: var int, minN, maxN: int, line: int): int =\n  var n = 0\n  while n < maxN and tmIsDigit(tmCharAt(s, pos)):\n    result = result * 10 + (ord(s[pos]) - ord(\'0\'))\n    pos += 1\n    n += 1\n  if n < minN: tmParseFail(line, s, pos, "digit expected")\n\n# case-insensitive match of one of `names` at `pos`; returns its index and advances `pos`\nproc tmMatchName(s: string, pos: var int, names: openArray[string], line: int): int =\n  result = -1\n  for i in 0 ..< names.len:\n    if result < 0 and cmpIgnoreCase(tmSlice(s, pos, pos + names[i].len), names[i]) == 0: result = i\n  if result < 0: tmParseFail(line, s, pos, "name expected")\n  pos += names[result].len\n\nproc tmExpect(s: string, pos: var int, lit: string, line: int) =\n  if tmSlice(s, pos, pos + lit.len) != lit: tmParseFail(line, s, pos, "\'" & lit & "\' expected")\n  pos += lit.len\n\n# Z, +hh, +hhmm or +hh:mm; returns seconds east of UTC\nproc tmReadOffset(s: string, pos: var int, line: int): int =\n  let c = tmCharAt(s, pos)\n  if c == "Z" or c == "z":\n    pos += 1\n    return 0\n  if c != "+" and c != "-": tmParseFail(line, s, pos, "UTC offset expected")\n  pos += 1\n  let hh = tmDigits(s, pos, 2, 2, line)\n  var mm = 0\n  if tmCharAt(s, pos) == ":":\n    pos += 1\n    mm = tmDigits(s, pos, 2, 2, line)\n  elif tmIsDigit(tmCharAt(s, pos)):\n    mm = tmDigits(s, pos, 2, 2, line)\n  let total = hh * 3600 + mm * 60\n  if c == "-": -total else: total\n\n# validated construction from wall-clock fields; raises ValueError for an impossible date, time or offset\nproc tmMake(year, month, monthday, hour, minute, second, nanos: int, z: TmZone, line: int): TmDT =\n  if not tmValidDate(year, month, monthday):\n    tmFail(line, "invalid date: " & tmPad(year, 4) & "-" & tmPad(month, 2) & "-" & tmPad(monthday, 2))\n  if hour < 0 or hour > 23 or minute < 0 or minute > 59 or second < 0 or second > 59:\n    tmFail(line, "invalid time of day: " & $hour & ":" & $minute & ":" & $second)\n  if nanos < 0 or nanos > 999_999_999: tmFail(line, "invalid nanosecond: " & $nanos)\n  if z.kind == 2 and (z.east <= -86400 or z.east >= 86400):\n    tmFail(line, "invalid UTC offset: " & $z.east & " seconds")\n  tmFromWall(year, month, monthday, hour, minute, second, nanos, z)\n\nproc tmParse(s, pattern: string, z: TmZone, line: int): TmDT =\n  var year = 1970\n  var month = 1\n  var monthday = 1\n  var hour = 0\n  var minute = 0\n  var second = 0\n  var nano = 0\n  var zone = z\n  var fixedOff = 0\n  var hasOff = false\n  var pm = -1\n  var h12 = false\n  var pos = 0\n  for t in tmTokenize(pattern, line):\n    if t.isLit:\n      tmExpect(s, pos, t.text, line)\n      continue\n    let c = t.text[0]\n    let k = t.text.len\n    case c\n    of \'y\':\n      if k == 2:\n        let yy = tmDigits(s, pos, 2, 2, line)\n        year = if yy < 70: 2000 + yy else: 1900 + yy\n      elif k == 1: year = tmDigits(s, pos, 1, 9, line)\n      else: year = tmDigits(s, pos, k, k, line)\n    of \'M\':\n      if k == 1: month = tmDigits(s, pos, 1, 2, line)\n      elif k == 2: month = tmDigits(s, pos, 2, 2, line)\n      elif k == 3: month = tmMatchName(s, pos, tmMonthShort, line) + 1\n      else: month = tmMatchName(s, pos, tmMonthNames, line) + 1\n    of \'d\':\n      if k == 1: monthday = tmDigits(s, pos, 1, 2, line)\n      elif k == 2: monthday = tmDigits(s, pos, 2, 2, line)\n      elif k == 3: discard tmMatchName(s, pos, tmDayShort, line)\n      else: discard tmMatchName(s, pos, tmDayNames, line)\n    of \'H\': hour = tmDigits(s, pos, k, 2, line)\n    of \'h\':\n      hour = tmDigits(s, pos, k, 2, line)\n      h12 = true\n    of \'m\': minute = tmDigits(s, pos, k, 2, line)\n    of \'s\': second = tmDigits(s, pos, k, 2, line)\n    of \'t\':\n      if k == 1: pm = tmMatchName(s, pos, ["A", "P"], line)\n      else: pm = tmMatchName(s, pos, ["AM", "PM"], line)\n    of \'f\': nano = tmDigits(s, pos, k, k, line) * tmPow10(9 - k)\n    of \'z\':\n      fixedOff = tmReadOffset(s, pos, line)\n      hasOff = true\n    else: discard\n  if pos != s.len: tmParseFail(line, s, pos, "unexpected trailing text")\n  if h12 and pm >= 0: hour = hour mod 12 + 12 * pm\n  if hasOff: zone = TmZone(kind: 2, east: fixedOff)\n  tmMake(year, month, monthday, hour, minute, second, nano, zone, line)\n\n# ISO 8601: 2024-03-05, 2024-03-05T14:30, 2024-03-05 14:30:15.25, 2024-03-05T14:30:00Z, ...+07:00\nproc tmParseIso(text: string, z: TmZone, line: int): TmDT =\n  let s = text.strip()\n  var pos = 0\n  var hour = 0\n  var minute = 0\n  var second = 0\n  var nano = 0\n  var zone = z\n  let year = tmDigits(s, pos, 4, 4, line)\n  tmExpect(s, pos, "-", line)\n  let month = tmDigits(s, pos, 2, 2, line)\n  tmExpect(s, pos, "-", line)\n  let monthday = tmDigits(s, pos, 2, 2, line)\n  if pos < s.len:\n    let sep = tmCharAt(s, pos)\n    if sep != "T" and sep != "t" and sep != " ": tmParseFail(line, s, pos, "\'T\' expected")\n    pos += 1\n    hour = tmDigits(s, pos, 2, 2, line)\n    tmExpect(s, pos, ":", line)\n    minute = tmDigits(s, pos, 2, 2, line)\n    if tmCharAt(s, pos) == ":":\n      pos += 1\n      second = tmDigits(s, pos, 2, 2, line)\n      if tmCharAt(s, pos) == ".":\n        pos += 1\n        let start = pos\n        let v = tmDigits(s, pos, 1, 9, line)\n        nano = v * tmPow10(9 - (pos - start))\n    if pos < s.len:\n      zone = TmZone(kind: 2, east: tmReadOffset(s, pos, line))\n  if pos != s.len: tmParseFail(line, s, pos, "unexpected trailing text")\n  tmMake(year, month, monthday, hour, minute, second, nano, zone, line)\n\n# ---- printing hooks (called by valToStr in 05) --------------------------------------------------------------\n\n# "" when `v` is not one of the native time objects\nproc timeObjToStr(v: Val): string =\n  if v.vObj.typ == tDateTime: tmIso(tmValDt(v))\n  elif v.vObj.typ == tDuration: tmDurStr(tmValDur(v))\n  elif v.vObj.typ == tTimeInterval: tmIntStr(tmValInt(v))\n  elif v.vObj.typ == tTimezone: v.vObj.fields.items[0].val.vStr\n  else: ""\n\n# "" when `v` is not a Month or WeekDay (those print their full name)\nproc timeEnumToStr(v: Val): string =\n  if v.vEnumType == tMonth: tmMonthNames[v.vEnumOrd]\n  elif v.vEnumType == tWeekDay: tmDayNames[v.vEnumOrd]\n  else: ""\n\n# ---- signatures (read by checkBuiltinCall in 09) ------------------------------------------------------------\n# type codes: i int, f float, s string, b bool, dt DateTime, du Duration, ti TimeInterval, z Timezone,\n# mo Month, wd WeekDay; return codes add "iso" (the isoWeek tuple)\n\ntype TmSig = object\n  minArgs: int\n  params: seq[string]\n  ret: string\n\nproc tmSig(minArgs: int, params: seq[string], ret: string): TmSig =\n  TmSig(minArgs: minArgs, params: params, ret: ret)\n\nproc tmSigOf(name: string): TmSig =\n  case name\n  of "now", "utcNow", "utc", "local": tmSig(0, @[], (if name in ["now", "utcNow"]: "dt" else: "z"))\n  of "epochTime": tmSig(0, @[], "f")\n  of "fixedZone": tmSig(1, @["i"], "z")\n  of "initDateTime": tmSig(3, @["i", "mo", "i", "i", "i", "i", "i", "z"], "dt")\n  of "initDuration": tmSig(0, @["i", "i", "i", "i", "i", "i", "i", "i"], "du")\n  of "initTimeInterval": tmSig(0, @["i", "i", "i", "i", "i", "i", "i", "i", "i", "i"], "ti")\n  of "fromUnix": tmSig(1, @["i", "z"], "dt")\n  of "toUnix": tmSig(1, @["dt"], "i")\n  of "inZone": tmSig(2, @["dt", "z"], "dt")\n  of "toUtc", "toLocal": tmSig(1, @["dt"], "dt")\n  of "isLeapYear": tmSig(1, @["i"], "b")\n  of "getDaysInMonth": tmSig(2, @["mo", "i"], "i")\n  of "getDaysInYear": tmSig(1, @["i"], "i")\n  of "getDayOfWeek": tmSig(3, @["i", "mo", "i"], "wd")\n  of "getDayOfYear": tmSig(3, @["i", "mo", "i"], "i")\n  of "isoWeek": tmSig(1, @["dt"], "iso")\n  of "monthNumber": tmSig(1, @["mo"], "i")\n  of "toMonth": tmSig(1, @["i"], "mo")\n  of "isNegative": tmSig(1, @["du"], "b")\n  of "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds",\n     "inNanoseconds": tmSig(1, @["du"], "i")\n  of "format": tmSig(2, @["dt", "s"], "s")\n  of "parse": tmSig(2, @["s", "s", "z"], "dt")\n  of "parseIso": tmSig(1, @["s", "z"], "dt")\n  else: tmSig(-1, @[], "")\n\nproc tmCodeType(code: string): NType =\n  case code\n  of "i": tInt\n  of "f": tFloat\n  of "s": tStr\n  of "b": tBool\n  of "dt": tDateTime\n  of "du": tDuration\n  of "ti": tTimeInterval\n  of "z": tTimezone\n  of "mo": tMonth\n  of "wd": tWeekDay\n  of "iso": NType(kind: tkTuple, tupFields: @[("year", tInt), ("week", tInt)])\n  else: tVoid\n\n# `t` is the checked type of an argument\nproc tmTypeFits(code: string, t: NType): bool =\n  let want = tmCodeType(code)\n  if want.kind in {tkInt, tkFloat, tkStr, tkBool}: t.kind == want.kind\n  else: t == want\n\nproc tmIsTimeType(t: NType): bool =\n  t == tDateTime or t == tDuration or t == tTimeInterval\n\n# result type of the internal operator builtins; nil when the operand types do not fit\nproc tmOpResult(fn: string, a, b: NType): NType =\n  let isCmp = fn == "timeLt" or fn == "timeLe" or fn == "timeEq"\n  case fn\n  of "timeNeg":\n    if a == tDuration or a == tTimeInterval: return a\n  of "timeAdd":\n    if a == tDateTime and (b == tDuration or b == tTimeInterval): return tDateTime\n    if a == tDuration and b == tDateTime: return tDateTime\n    if a == tDuration and b == tDuration: return tDuration\n    if a == tTimeInterval and b == tTimeInterval: return tTimeInterval\n  of "timeSub":\n    if a == tDateTime and (b == tDuration or b == tTimeInterval): return tDateTime\n    if a == tDateTime and b == tDateTime: return tDuration\n    if a == tDuration and b == tDuration: return tDuration\n    if a == tTimeInterval and b == tTimeInterval: return tTimeInterval\n  of "timeMul":\n    if a == tDuration and b.kind == tkInt: return tDuration\n    if a.kind == tkInt and b == tDuration: return tDuration\n  else:\n    if isCmp and ((a == tDateTime and b == tDateTime) or (a == tDuration and b == tDuration)): return tBool\n  nil\n\n# which internal builtin an operator on time values becomes: (builtin, swap the operands, negate the result);\n# the name is "" when the operands are not time values\nproc timeOpPlan(op: string, a, b: NType): (string, bool, bool, NType) =\n  if not (tmIsTimeType(a) or tmIsTimeType(b)): return ("", false, false, nil)\n  var fn = ""\n  var swap = false\n  var neg = false\n  case op\n  of "+": fn = "timeAdd"\n  of "-": fn = "timeSub"\n  of "*": fn = "timeMul"\n  of "<": fn = "timeLt"\n  of "<=": fn = "timeLe"\n  of ">":\n    fn = "timeLt"\n    swap = true\n  of ">=":\n    fn = "timeLe"\n    swap = true\n  of "==": fn = "timeEq"\n  of "!=":\n    fn = "timeEq"\n    neg = true\n  else: return ("", false, false, nil)\n  let res = (if swap: tmOpResult(fn, b, a) else: tmOpResult(fn, a, b))\n  if res.isNil: return ("", false, false, nil)\n  (fn, swap, neg, (if neg: tBool else: res))\n\n# ---- runtime ------------------------------------------------------------------------------------------------\n\nproc tmArgZone(a: seq[Val], i: int): TmZone =\n  if a.len > i: tmReadZone(a[i]) else: TmZone(kind: 0, east: 0)\n\nproc evalTimeBuiltin(name: string, a: seq[Val], line: int): Val =\n  case name\n  of "now":\n    let t = getTime()\n    return tmDtVal(tmFromInstant(int(t.toUnix), t.nanosecond, TmZone(kind: 1, east: 0)))\n  of "utcNow":\n    let t = getTime()\n    return tmDtVal(tmFromInstant(int(t.toUnix), t.nanosecond, TmZone(kind: 0, east: 0)))\n  of "epochTime":\n    return Val(kind: vkFloat, vFloat: epochTime())\n  of "utc": return tmZoneVal(TmZone(kind: 0, east: 0))\n  of "local": return tmZoneVal(TmZone(kind: 1, east: 0))\n  of "fixedZone":\n    if a[0].vInt <= -86400 or a[0].vInt >= 86400: tmFail(line, "invalid UTC offset: " & $a[0].vInt & " seconds")\n    return tmZoneVal(TmZone(kind: 2, east: a[0].vInt))\n  of "initDateTime":\n    let nano = (if a.len > 6: a[6].vInt else: 0)\n    let hour = (if a.len > 3: a[3].vInt else: 0)\n    let minute = (if a.len > 4: a[4].vInt else: 0)\n    let second = (if a.len > 5: a[5].vInt else: 0)\n    return tmDtVal(tmMake(a[2].vInt, a[1].vEnumOrd + 1, a[0].vInt, hour, minute, second, nano, tmArgZone(a, 7), line))\n  of "initDuration":\n    var v: array[8, int]\n    for i in 0 ..< a.len: v[i] = a[i].vInt\n    # nanoseconds, microseconds, milliseconds, seconds, minutes, hours, days, weeks\n    return tmDurVal(tmDur(v[3] + v[4] * 60 + v[5] * 3600 + v[6] * 86400 + v[7] * 604800,\n                          v[2] * 1_000_000 + v[1] * 1000 + v[0]))\n  of "initTimeInterval":\n    var v: array[10, int]\n    for i in 0 ..< a.len: v[i] = a[i].vInt\n    return tmIntVal(TmInt(nanoseconds: v[0], microseconds: v[1], milliseconds: v[2], seconds: v[3], minutes: v[4],\n                          hours: v[5], days: v[6], weeks: v[7], months: v[8], years: v[9]))\n  of "fromUnix":\n    return tmDtVal(tmFromInstant(a[0].vInt, 0, tmArgZone(a, 1)))\n  of "toUnix":\n    return tmI(tmUnix(tmValDt(a[0])))\n  of "inZone":\n    let d = tmValDt(a[0])\n    return tmDtVal(tmFromInstant(tmUnix(d), d.nanosecond, tmReadZone(a[1])))\n  of "toUtc", "toLocal":\n    let d = tmValDt(a[0])\n    return tmDtVal(tmFromInstant(tmUnix(d), d.nanosecond, TmZone(kind: (if name == "toUtc": 0 else: 1), east: 0)))\n  of "isLeapYear": return tmB(tmIsLeap(a[0].vInt))\n  of "getDaysInMonth": return tmI(tmDaysInMonth(a[1].vInt, a[0].vEnumOrd + 1))\n  of "getDaysInYear": return tmI(if tmIsLeap(a[0].vInt): 366 else: 365)\n  of "getDayOfWeek", "getDayOfYear":\n    let y = a[2].vInt\n    let m = a[1].vEnumOrd + 1\n    let day = a[0].vInt\n    if not tmValidDate(y, m, day): tmFail(line, "invalid date: " & tmPad(y, 4) & "-" & tmPad(m, 2) & "-" & tmPad(day, 2))\n    let z = tmDaysFromCivil(y, m, day)\n    if name == "getDayOfWeek":\n      return Val(kind: vkEnum, vEnumOrd: tmFloorMod(z + 3, 7), vEnumType: tWeekDay)\n    return tmI(z - tmDaysFromCivil(y, 1, 1) + 1)\n  of "isoWeek":\n    let d = tmValDt(a[0])\n    let thursday = tmDaysFromCivil(d.year, d.month, d.monthday) + 3 - tmWeekDayIndex(d)\n    let (iy, _, _) = tmCivilFromDays(thursday)\n    let wk = (thursday - tmDaysFromCivil(iy, 1, 1)) div 7 + 1\n    return Val(kind: vkTuple, vTup: TupRef(fields: @[("year", tmI(iy)), ("week", tmI(wk))]))\n  of "monthNumber": return tmI(a[0].vEnumOrd + 1)\n  of "toMonth":\n    if a[0].vInt < 1 or a[0].vInt > 12: tmFail(line, "invalid month: " & $a[0].vInt)\n    return Val(kind: vkEnum, vEnumOrd: a[0].vInt - 1, vEnumType: tMonth)\n  of "isNegative": return tmB(tmValDur(a[0]).secs < 0)\n  of "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds":\n    return tmI(tmDurIn(tmValDur(a[0]), name))\n  of "format":\n    return tmS(tmFormat(tmValDt(a[0]), a[1].vStr, line))\n  of "parse":\n    return tmDtVal(tmParse(a[0].vStr, a[1].vStr, tmArgZone(a, 2), line))\n  of "parseIso":\n    return tmDtVal(tmParseIso(a[0].vStr, tmArgZone(a, 1), line))\n  # ---- operators lowered by the type checker ----\n  of "timeNeg":\n    if a[0].vObj.typ == tDuration:\n      let d = tmValDur(a[0])\n      return tmDurVal(tmDur(-d.secs, -d.nanos))\n    let t = tmValInt(a[0])\n    return tmIntVal(TmInt(nanoseconds: -t.nanoseconds, microseconds: -t.microseconds, milliseconds: -t.milliseconds,\n                          seconds: -t.seconds, minutes: -t.minutes, hours: -t.hours, days: -t.days, weeks: -t.weeks,\n                          months: -t.months, years: -t.years))\n  of "timeAdd", "timeSub":\n    let sign = (if name == "timeAdd": 1 else: -1)\n    let lty = a[0].vObj.typ\n    let rty = a[1].vObj.typ\n    if lty == tDateTime and rty == tDuration:\n      let du = tmValDur(a[1])\n      return tmDtVal(tmAddDur(tmValDt(a[0]), tmDur(sign * du.secs, sign * du.nanos)))\n    if lty == tDateTime and rty == tTimeInterval:\n      return tmDtVal(tmAddInterval(tmValDt(a[0]), tmValInt(a[1]), sign))\n    if lty == tDuration and rty == tDateTime:\n      let du = tmValDur(a[0])\n      return tmDtVal(tmAddDur(tmValDt(a[1]), du))\n    if lty == tDateTime and rty == tDateTime:\n      let x = tmValDt(a[0])\n      let y = tmValDt(a[1])\n      return tmDurVal(tmDur(tmUnix(x) - tmUnix(y), x.nanosecond - y.nanosecond))\n    if lty == tDuration:\n      let x = tmValDur(a[0])\n      let y = tmValDur(a[1])\n      return tmDurVal(tmDur(x.secs + sign * y.secs, x.nanos + sign * y.nanos))\n    let x = tmValInt(a[0])\n    let y = tmValInt(a[1])\n    return tmIntVal(TmInt(nanoseconds: x.nanoseconds + sign * y.nanoseconds,\n                          microseconds: x.microseconds + sign * y.microseconds,\n                          milliseconds: x.milliseconds + sign * y.milliseconds, seconds: x.seconds + sign * y.seconds,\n                          minutes: x.minutes + sign * y.minutes, hours: x.hours + sign * y.hours,\n                          days: x.days + sign * y.days, weeks: x.weeks + sign * y.weeks,\n                          months: x.months + sign * y.months, years: x.years + sign * y.years))\n  of "timeMul":\n    let du = (if a[0].kind == vkInt: tmValDur(a[1]) else: tmValDur(a[0]))\n    let n = (if a[0].kind == vkInt: a[0].vInt else: a[1].vInt)\n    return tmDurVal(tmDur(du.secs * n, du.nanos * n))\n  of "timeLt", "timeLe", "timeEq":\n    var c = 0\n    if a[0].vObj.typ == tDateTime:\n      c = tmCmpDt(tmValDt(a[0]), tmValDt(a[1]))\n    else:\n      let x = tmValDur(a[0])\n      let y = tmValDur(a[1])\n      c = (if x.secs != y.secs: (if x.secs < y.secs: -1 else: 1)\n           elif x.nanos != y.nanos: (if x.nanos < y.nanos: -1 else: 1) else: 0)\n    return tmB(if name == "timeLt": c < 0 elif name == "timeLe": c <= 0 else: c == 0)\n  else:\n    return Val(kind: vkVoid)\n')

p.new_file("tests/new/n170_times_types.expected", "test n170_times_types.expected",
r"""2024-03-05T14:30:15.123+07:00
2000-01-01T00:00:00Z
2024 March 5 14 30 15 123000000
Tuesday 65 false -25200 +07:00
UTC 0 UTC -03:30
true true 3 December
January Sunday
1709623815 946684800
2024-03-05T14:30:15+07:00
1970-01-01T00:00:00Z 1969-12-31T23:59:59Z
2023-11-14T17:13:20-05:00
0 -1
2024-02-29T23:00:00Z
false true true
29 28 366 365
Tuesday 65 Tuesday
Monday Friday
2020 W53
2025 W1
true
""")

p.new_file("tests/new/n170_times_types.nash", "test n170_times_types.nash",
r"""let d = initDateTime(5, mMar, 2024, 14, 30, 15, 123_000_000, fixedZone(7 * 3600))
let u = initDateTime(1, mJan, 2000)
echo d
echo u
echo d.year, " ", d.month, " ", d.monthday, " ", d.hour, " ", d.minute, " ", d.second, " ", d.nanosecond
echo d.weekday, " ", d.yearday, " ", d.isDst, " ", d.utcOffset, " ", d.zone
echo u.zone, " ", u.utcOffset, " ", utc().name, " ", fixedZone(-12600)
echo d.month == mMar, " ", d.weekday == dTue, " ", monthNumber(d.month), " ", toMonth(12)
echo mJan, " ", dSun
echo toUnix(d), " ", toUnix(u)
echo fromUnix(1709623815, fixedZone(25200))
echo fromUnix(0), " ", fromUnix(-1)
echo fromUnix(1700000000, zone = fixedZone(-5 * 3600))
echo initDateTime(1, mJan, 1970).toUnix(), " ", initDateTime(31, mDec, 1969, 23, 59, 59).toUnix()
echo initDateTime(monthday = 29, month = mFeb, year = 2024, hour = 23)
echo isLeapYear(1900), " ", isLeapYear(2000), " ", isLeapYear(2024)
echo getDaysInMonth(mFeb, 2024), " ", getDaysInMonth(mFeb, 2023), " ", getDaysInYear(2024), " ", getDaysInYear(2023)
echo getDayOfWeek(5, mMar, 2024), " ", getDayOfYear(5, mMar, 2024), " ", getDayOfWeek(29, mFeb, 1600)
echo initDateTime(1, mJan, 1).weekday, " ", initDateTime(31, mDec, 9999).weekday
let w = isoWeek(initDateTime(3, mJan, 2021))
echo w.year, " W", w.week
let w2 = isoWeek(initDateTime(30, mDec, 2024))
echo w2.year, " W", w2.week
let e: DateTime = d
echo e == d
""")

p.new_file("tests/new/n171_times_arith.expected", "test n171_times_arith.expected",
r"""1 hour and 30 minute
1 week, 2 day, 3 hour, 4 second and 5 millisecond
0 nanoseconds 1 second 1 microsecond and 500 nanosecond
-1 hour and 30 minute 3 hour 45 minute
4 hour and 30 minute 3 hour
90 5400 1 5400000 9 1
-1 -1500 2000
true true true false false true
true false
2024-03-05T16:00:15+07:00
2024-03-05T13:00:15+07:00
2024-03-05T16:00:15+07:00
2024-04-04T14:30:15+07:00 2024-03-05T14:30:16.25+07:00
2024-03-05T14:30:16+07:00
12 hour
-1 day
true false false true true false
0 nanoseconds
2024-03-05T07:30:15Z 2024-03-05T02:30:15-05:00 2024-03-05T07:30:15Z
true 7
1 month and 2 day -1 month and -2 day 2 month and 4 day 1 month
0 nanoseconds 1 year, 2 month, 3 week, 4 hour and 5 nanosecond
""")

p.new_file("tests/new/n171_times_arith.nash", "test n171_times_arith.nash",
r"""let d = initDateTime(5, mMar, 2024, 14, 30, 15, zone = fixedZone(7 * 3600))
let h = initDuration(hours = 1, minutes = 30)
echo h
echo initDuration(weeks = 1, days = 2, hours = 3, seconds = 4, milliseconds = 5)
echo initDuration(), " ", initDuration(seconds = 1), " ", initDuration(nanoseconds = 1500)
echo -h, " ", h + h, " ", h - initDuration(minutes = 45)
echo h * 3, " ", 2 * h
echo inMinutes(h), " ", inSeconds(h), " ", inHours(h), " ", inMilliseconds(h), " ", inDays(initDuration(days = 9)), " ", inWeeks(initDuration(days = 9))
echo inSeconds(-initDuration(milliseconds = 1500)), " ", inMilliseconds(-initDuration(milliseconds = 1500)), " ", inNanoseconds(initDuration(microseconds = 2))
echo h < initDuration(hours = 2), " ", h <= h, " ", h == initDuration(minutes = 90), " ", h > initDuration(hours = 2), " ", h != h, " ", h >= h
echo isNegative(-h), " ", isNegative(h)
echo d + h
echo d - h
echo h + d
echo d + initDuration(days = 30), " ", d + initDuration(milliseconds = 1250)
echo d + initDuration(nanoseconds = 999_999_999) + initDuration(nanoseconds = 1)
echo initDateTime(6, mMar, 2024) - initDateTime(5, mMar, 2024, 12)
echo initDateTime(5, mMar, 2024) - initDateTime(6, mMar, 2024)
let utcT = initDateTime(5, mMar, 2024, 7, 30, 15)
echo d == utcT, " ", d != utcT, " ", d < utcT, " ", d >= utcT, " ", d <= utcT, " ", d > utcT
echo d - utcT
echo inZone(d, utc()), " ", inZone(d, fixedZone(-5 * 3600)), " ", toUtc(d)
echo toUtc(d) == d, " ", inZone(d, utc()).hour
let ti = initTimeInterval(months = 1, days = 2)
echo ti, " ", -ti, " ", ti + ti, " ", ti - initTimeInterval(days = 2)
echo initTimeInterval(), " ", initTimeInterval(years = 1, months = 2, weeks = 3, hours = 4, nanoseconds = 5)
""")

p.new_file("tests/new/n172_times_calendar.expected", "test n172_times_calendar.expected",
r"""2024-02-29T10:20:30.5Z
2025-02-28T10:20:30.5Z
2023-11-30T10:20:30.5Z
2022-12-31T10:20:30.5Z
2025-02-28T00:00:00Z 2028-02-29T00:00:00Z
2024-03-01T10:20:30.5Z 2023-12-31T10:20:30.5Z 2024-02-14T10:20:30.5Z
2024-03-02T06:20:30.5Z
2024-02-01T01:00:30.5Z
2024-01-31T10:20:31Z
2023-12-31T00:00:00Z
1969-12-31T23:59:59Z
29 February
-62135596800 253402300799
0001-01-01T00:00:00Z 9999-12-31T23:59:59Z
0 24
""")

p.new_file("tests/new/n172_times_calendar.nash", "test n172_times_calendar.nash",
r"""let a = initDateTime(31, mJan, 2024, 10, 20, 30, 500_000_000)
echo a + initTimeInterval(months = 1)
echo a + initTimeInterval(months = 13)
echo a - initTimeInterval(months = 2)
echo a - initTimeInterval(months = 13)
echo initDateTime(29, mFeb, 2024) + initTimeInterval(years = 1), " ", initDateTime(29, mFeb, 2024) + initTimeInterval(years = 4)
echo a + initTimeInterval(days = 30), " ", a - initTimeInterval(days = 31), " ", a + initTimeInterval(weeks = 2)
echo a + initTimeInterval(months = 1, days = 1, hours = 20)
echo a + initTimeInterval(hours = 14, minutes = 40)
echo a + initTimeInterval(milliseconds = 500)
echo initDateTime(1, mJan, 2024) - initTimeInterval(days = 1)
echo initDateTime(1, mJan, 1970) - initDuration(seconds = 1)
echo (a + initTimeInterval(months = 1)).monthday, " ", (a + initTimeInterval(months = 1)).month
echo toUnix(initDateTime(1, mJan, 1)), " ", toUnix(initDateTime(31, mDec, 9999, 23, 59, 59))
echo fromUnix(-62135596800), " ", fromUnix(253402300799)
echo (a - a).inNanoseconds(), " ", (a + initDuration(days = 1) - a).inHours()
""")

p.new_file("tests/new/n173_times_format.expected", "test n173_times_format.expected",
r"""2024-03-05T14:30:15.123+07:00
2024-03-05 14:30:15
Tuesday, 5 March 2024
Tue 05 Mar 24
2:30 PM | 02:30 P
14:30:15 3/5/2024
14:30:15.123 / 1 / 123000
+07:00 | +07 | +7
2024-03-05T14:30
it's 5 Mar
12:05 AM 12:05 PM
2024-03-05T01:02:03-03:30
2024-03-05T01:02:03.000000005Z
at 2024-03-05T14:30:15.123+07:00
2024-03-05T14:30:00Z
1970-01-01T00:00:00Z 1970-01-01T12:00:00Z
2024-03-05T00:00:00Z
2024-03-05T00:00:00Z 1999-03-05T00:00:00Z
2024-03-05T14:30:15.5+07:00
2024-03-05T00:00:00+01:00
2024-03-05T00:00:00Z 2024-03-05T14:30:00Z
2024-03-05T14:30:15.25Z
2024-03-05T14:30:15Z 2024-03-05T14:30:15+07:00 2024-03-05T14:30:15-03:30
true
2024-03-05T14:30:15Z
true
true
invalid date: 2024-02-30
cannot parse '2024-03-05T14:30:15 junk': UTC offset expected at position 19
cannot parse '5 Foo 2024': name expected at position 2
unterminated quote in time format: yyyy 'oops
invalid UTC offset: 86400 seconds
invalid month: 13
""")

p.new_file("tests/new/n173_times_format.nash", "test n173_times_format.nash",
r"""let d = initDateTime(5, mMar, 2024, 14, 30, 15, 123_000_000, fixedZone(7 * 3600))
echo d
echo format(d, "yyyy-MM-dd HH:mm:ss")
echo d.format("dddd, d MMMM yyyy")
echo format(d, "ddd dd MMM yy")
echo format(d, "h:mm tt | hh:mm t")
echo format(d, "H:m:s M/d/y")
echo format(d, "HH:mm:ss.fff / f / ffffff")
echo format(d, "zzz | zz | z")
echo format(d, "yyyy-MM-dd'T'HH:mm")
echo format(d, "'it''s' d MMM")
echo format(initDateTime(5, mMar, 2024, 0, 5), "h:mm tt"), " ", format(initDateTime(5, mMar, 2024, 12, 5), "h:mm tt")
echo initDateTime(5, mMar, 2024, 1, 2, 3, 0, fixedZone(-(3 * 3600 + 30 * 60)))
echo initDateTime(5, mMar, 2024, 1, 2, 3, 5)
echo &"at {d}"
echo parse("05/03/2024 2:30 PM", "dd/MM/yyyy h:mm tt")
echo parse("12:00 AM", "hh:mm tt"), " ", parse("12:00 PM", "hh:mm tt")
echo parse("Tue 5 March 2024", "ddd d MMMM yyyy")
echo parse("5 mar 24", "d MMM yy"), " ", parse("5 Mar 99", "d MMM yy")
echo parse("2024-03-05 14:30:15.5 +0700", "yyyy-MM-dd HH:mm:ss.f zzz")
echo parse("2024-03-05", "yyyy-MM-dd", fixedZone(3600))
echo parseIso("2024-03-05"), " ", parseIso("2024-03-05T14:30")
echo parseIso("2024-03-05 14:30:15.25")
echo parseIso("2024-03-05T14:30:15Z"), " ", parseIso("2024-03-05T14:30:15+07:00"), " ", parseIso("2024-03-05T14:30:15-0330")
echo parseIso("2024-03-05T14:30:15.123456789+07:00") == parseIso("2024-03-05T07:30:15.123456789Z")
echo parseIso("  2024-03-05T14:30:15  ")
echo parseIso($d) == d
echo parse(format(d, "yyyy MMMM dd HH:mm:ss.fff zzz"), "yyyy MMMM dd HH:mm:ss.fff zzz") == d
try:
  discard parseIso("2024-02-30")
except ValueError as e:
  echo e.msg
try:
  discard parseIso("2024-03-05T14:30:15 junk")
except ValueError as e:
  echo e.msg
try:
  discard parse("5 Foo 2024", "d MMM yyyy")
except ValueError as e:
  echo e.msg
try:
  discard format(d, "yyyy 'oops")
except ValueError as e:
  echo e.msg
try:
  discard fixedZone(86400)
except ValueError as e:
  echo e.msg
try:
  discard toMonth(13)
except ValueError as e:
  echo e.msg
""")

p.new_file("tests/new/n174_times_error_date.nash", "test n174_times_error_date.nash",
r"""# expect-error: invalid date: 2023-02-29
discard initDateTime(29, mFeb, 2023)
""")

p.new_file("tests/new/n175_times_error_parse.nash", "test n175_times_error_parse.nash",
r"""# expect-error: cannot parse '2024/03/05'
discard parse("2024/03/05", "yyyy-MM-dd")
""")

p.new_file("tests/new/n176_times_clock.expected", "test n176_times_clock.expected",
r"""true Local UTC
true
true true
true
1700000000 Local
true Local
0 12
""")

p.new_file("tests/new/n176_times_clock.nash", "test n176_times_clock.nash",
r"""let t = now()
let u = utcNow()
echo t.year >= 2024, " ", t.zone.name, " ", u.zone.name
echo (t - u).inSeconds() < 5 and (u - t).inSeconds() < 5
echo toUnix(t) == toUnix(t.inZone(utc())), " ", inZone(t, local()) == t
echo epochTime() > 1700000000.0
echo toUnix(fromUnix(1700000000, local())), " ", fromUnix(1700000000, local()).zone.name
echo toLocal(u) == u, " ", toLocal(u).zone.name
echo initDateTime(1, mJan, 2024, 0, 0, 0, 0, local()).hour, " ", initDateTime(1, mJan, 2024, 12, 0, 0, 0, local()).hour
""")

p.edit("nash.nim", "include the date/time part after 04",
r"""include "src/04_types_ast.nim"
""",
r"""include "src/04_types_ast.nim"
include "src/04b_times.nim"
""")

p.edit("src/05_values_json.nim", "valToStr: Month/WeekDay print their full name",
r"""  of vkEnum: v.vEnumType.enumMembers[v.vEnumOrd]
  of vkSeq:
    "@[" & v.vSeq.data.mapIt(valToStr(it, true)).join(", ") & "]"
""",
r"""  of vkEnum:
    let ts = timeEnumToStr(v)
    if ts.len > 0: ts else: v.vEnumType.enumMembers[v.vEnumOrd]
  of vkSeq:
    "@[" & v.vSeq.data.mapIt(valToStr(it, true)).join(", ") & "]"
""")

p.edit("src/05_values_json.nim", "valToStr: DateTime/Duration/TimeInterval/Timezone print as text",
r"""  of vkObject:
    var parts: seq[string]
    for k, val in v.vObj.fields:
      parts.add(k & ": " & valToStr(val, true))
""",
r"""  of vkObject:
    let ts = timeObjToStr(v)
    if ts.len > 0: return ts
    var parts: seq[string]
    for k, val in v.vObj.fields:
      parts.add(k & ": " & valToStr(val, true))
""")

p.edit("src/08_typechecker_core.nim", "register the date/time types and the Month/WeekDay constants",
r"""  result.types["Process"] = tProcess
""",
r"""  result.types["Process"] = tProcess
  # NOTE(design): the date/time types are always visible (no import); see 04b_times.nim
  for tt in [tDateTime, tDuration, tTimeInterval, tTimezone, tMonth, tWeekDay]:
    result.types[(if tt.kind == tkEnum: tt.enumName else: tt.objName)] = tt
  for tt in [tMonth, tWeekDay]:
    for idx, m in tt.enumMembers:
      g.syms[m] = SymInfo(typ: tt, mutable: false, isGlobal: true, isEnumConst: true, slot: idx)
""")

p.edit("src/09_typechecker_builtins.nim", "internal time operator builtins",
r"""  template argT(idx: int): NType = tc.checkExpr(args[idx])

  case name
  # Input & Terminal
""",
r"""  template argT(idx: int): NType = tc.checkExpr(args[idx])

  if name in tmOpNames:      # the operators on date/time values are lowered to these in 10
    reqCount(1, 2)
    let ta = argT(0)
    let tb = (if args.len > 1: argT(1) else: nil)
    let topRes = tmOpResult(name, ta, tb)
    if topRes.isNil: cfail("TypeError", "no '" & name & "' for these operand types", line, tc.curFile)
    return (true, topRes)

  case name
  # Input & Terminal
""")

p.edit("src/09_typechecker_builtins.nim", "date/time builtins (signatures come from tmSigOf in 04b)",
r"""    return (true, NType(kind: tkSeq, seqElem: elemOf(t0)))
  else:
    return (false, nil)
""",
r"""    return (true, NType(kind: tkSeq, seqElem: elemOf(t0)))
  # Date & time (types and signatures: 04b_times.nim)
  of "now", "utcNow", "epochTime", "utc", "local", "fixedZone", "initDateTime", "initDuration", "initTimeInterval", "fromUnix", "toUnix", "inZone", "toUtc", "toLocal", "isLeapYear", "getDaysInMonth", "getDaysInYear", "getDayOfWeek", "getDayOfYear", "isoWeek", "monthNumber", "toMonth", "isNegative", "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds", "format", "parse", "parseIso":
    let tsig = tmSigOf(name)
    reqCount(tsig.minArgs, tsig.params.len)
    for i in 0 ..< args.len:
      let at = argT(i)
      if not tmTypeFits(tsig.params[i], at):
        cfail("TypeError", "'" & name & "' argument " & $(i + 1) & " must be " & $tmCodeType(tsig.params[i]) &
              ", got " & $at, line, tc.curFile)
    return (true, tmCodeType(tsig.ret))
  else:
    return (false, nil)
""")

p.edit("src/10_typechecker_expr.nim", "binary operators on date/time values become builtin calls",
r"""      e[] = setCall[]
      return e.typ
    case e.binOp
""",
r"""      e[] = setCall[]
      return e.typ
    let (tfn, tswap, tneg, tres) = timeOpPlan(e.binOp, lt, rt)
    if tfn.len > 0:
      # NOTE(design): like the set operators, + - * < <= == > >= != on DateTime/Duration/TimeInterval become calls of
      # the internal builtins timeAdd.. (04b); `!=` is `not timeEq`, `>`/`>=` swap the operands
      let timeCall = Expr(line: e.line, kind: ekCall,
                          callTarget: Expr(line: e.line, kind: ekIdent, identName: tfn),
                          callArgs: (if tswap: @[e.binRight, e.binLeft] else: @[e.binLeft, e.binRight]), typ: tres)
      if tneg: e[] = Expr(line: e.line, kind: ekUnary, unOp: "not", unExpr: timeCall, typ: tBool)[]
      else: e[] = timeCall[]
      return e.typ
    case e.binOp
""")

p.edit("src/10_typechecker_expr.nim", "unary minus on Duration/TimeInterval",
r"""    of "-":
      if sub.kind notin {tkInt, tkFloat}: cfail("TypeError", "Unary '-' requires int or float", e.line, tc.curFile)
""",
r"""    of "-":
      let timeNegT = tmOpResult("timeNeg", sub, nil)
      if not timeNegT.isNil:
        e[] = Expr(line: e.line, kind: ekCall, callTarget: Expr(line: e.line, kind: ekIdent, identName: "timeNeg"),
                   callArgs: @[e.unExpr], typ: timeNegT)[]
        return e.typ
      if sub.kind notin {tkInt, tkFloat}: cfail("TypeError", "Unary '-' requires int or float", e.line, tc.curFile)
""")

p.edit("src/13_vm_builtins.nim", "date/time builtins run in 04b",
r"""    of "findExe":
      return (true, Val(kind: vkStr, vStr: findExe(av(0).vStr)))
""",
r"""    # ---- Date & time (04b_times.nim) ----
    of "now", "utcNow", "epochTime", "utc", "local", "fixedZone", "initDateTime", "initDuration", "initTimeInterval", "fromUnix", "toUnix", "inZone", "toUtc", "toLocal", "isLeapYear", "getDaysInMonth", "getDaysInYear", "getDayOfWeek", "getDayOfYear", "isoWeek", "monthNumber", "toMonth", "isNegative", "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds", "format", "parse", "parseIso", "timeAdd", "timeSub", "timeMul", "timeNeg", "timeLt", "timeLe", "timeEq":
      var timeArgs: seq[Val]
      for i in 0 ..< args.len: timeArgs.add(av(i))
      return (true, evalTimeBuiltin(name, timeArgs, line))
    of "findExe":
      return (true, Val(kind: vkStr, vStr: findExe(av(0).vStr)))
""")

p.edit("src/16_runner_docs.nim", "BuiltinDocs rows for the date/time builtins",
r"""  BuiltinDoc(name: "toJsonNode", sig: "toJsonNode(x: any): JsonNode", category: "JSON", desc: "Convert any Nash value to a JsonNode.")
]
""",
r"""  BuiltinDoc(name: "toJsonNode", sig: "toJsonNode(x: any): JsonNode", category: "JSON", desc: "Convert any Nash value to a JsonNode."),
  BuiltinDoc(name: "now", sig: "now(): DateTime", category: "Date/Time", desc: "The current time in the machine's local time zone (DST aware)."),
  BuiltinDoc(name: "utcNow", sig: "utcNow(): DateTime", category: "Date/Time", desc: "The current time in UTC."),
  BuiltinDoc(name: "epochTime", sig: "epochTime(): float", category: "Date/Time", desc: "Seconds since 1970-01-01 UTC as a float (sub-second resolution)."),
  BuiltinDoc(name: "utc", sig: "utc(): Timezone", category: "Date/Time", desc: "The UTC time zone."),
  BuiltinDoc(name: "local", sig: "local(): Timezone", category: "Date/Time", desc: "The local time zone of this machine; its offset follows DST."),
  BuiltinDoc(name: "fixedZone", sig: "fixedZone(seconds: int): Timezone", category: "Date/Time", desc: "A zone with a fixed offset of `seconds` EAST of UTC (+07:00 is 25200). |seconds| must be below 86400."),
  BuiltinDoc(name: "initDateTime", sig: "initDateTime(monthday: int, month: Month, year: int, hour: int = 0, minute: int = 0, second: int = 0, nanosecond: int = 0, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "A DateTime from wall-clock fields in `zone` (ValueError for an impossible date or time). Fields: year month monthday hour minute second nanosecond weekday yearday isDst utcOffset (seconds WEST, as in Nim) zone. Month is mJan..mDec."),
  BuiltinDoc(name: "initDuration", sig: "initDuration(nanoseconds: int = 0, microseconds: int = 0, milliseconds: int = 0, seconds: int = 0, minutes: int = 0, hours: int = 0, days: int = 0, weeks: int = 0): Duration", category: "Date/Time", desc: "An exact length of time. Operators: d + d, d - d, -d, d * n, n * d, < <= == > >= !=; dt + d, dt - d; dt - dt is a Duration."),
  BuiltinDoc(name: "initTimeInterval", sig: "initTimeInterval(nanoseconds: int = 0, microseconds: int = 0, milliseconds: int = 0, seconds: int = 0, minutes: int = 0, hours: int = 0, days: int = 0, weeks: int = 0, months: int = 0, years: int = 0): TimeInterval", category: "Date/Time", desc: "A calendar interval: dt + initTimeInterval(months = 1) clamps the day to the month (Jan 31 + 1 month = Feb 28/29), days and weeks keep the wall-clock time. Operators: ti + ti, ti - ti, -ti, dt + ti, dt - ti."),
  BuiltinDoc(name: "fromUnix", sig: "fromUnix(secs: int, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "The DateTime for `secs` seconds since 1970-01-01 UTC shown in `zone`."),
  BuiltinDoc(name: "toUnix", sig: "toUnix(dt: DateTime): int", category: "Date/Time", desc: "Whole seconds since 1970-01-01 UTC of the instant `dt` denotes."),
  BuiltinDoc(name: "inZone", sig: "inZone(dt: DateTime, zone: Timezone): DateTime", category: "Date/Time", desc: "The same instant shown in another zone."),
  BuiltinDoc(name: "toUtc", sig: "toUtc(dt: DateTime): DateTime", category: "Date/Time", desc: "The same instant in UTC."),
  BuiltinDoc(name: "toLocal", sig: "toLocal(dt: DateTime): DateTime", category: "Date/Time", desc: "The same instant in the machine's local zone."),
  BuiltinDoc(name: "isLeapYear", sig: "isLeapYear(year: int): bool", category: "Date/Time", desc: "True for a leap year of the proleptic Gregorian calendar."),
  BuiltinDoc(name: "getDaysInMonth", sig: "getDaysInMonth(month: Month, year: int): int", category: "Date/Time", desc: "Number of days of a month."),
  BuiltinDoc(name: "getDaysInYear", sig: "getDaysInYear(year: int): int", category: "Date/Time", desc: "365 or 366."),
  BuiltinDoc(name: "getDayOfWeek", sig: "getDayOfWeek(monthday: int, month: Month, year: int): WeekDay", category: "Date/Time", desc: "The weekday of a date (dMon..dSun); ValueError for an impossible date."),
  BuiltinDoc(name: "getDayOfYear", sig: "getDayOfYear(monthday: int, month: Month, year: int): int", category: "Date/Time", desc: "1-based day of the year of a date."),
  BuiltinDoc(name: "isoWeek", sig: "isoWeek(dt: DateTime): tuple[year: int, week: int]", category: "Date/Time", desc: "ISO 8601 week-based year and week number (weeks start on Monday)."),
  BuiltinDoc(name: "monthNumber", sig: "monthNumber(month: Month): int", category: "Date/Time", desc: "1 for mJan ... 12 for mDec (ord(month) is 0-based)."),
  BuiltinDoc(name: "toMonth", sig: "toMonth(n: int): Month", category: "Date/Time", desc: "The Month for 1..12 (ValueError otherwise)."),
  BuiltinDoc(name: "isNegative", sig: "isNegative(d: Duration): bool", category: "Date/Time", desc: "True when the duration is below zero."),
  BuiltinDoc(name: "inWeeks", sig: "inWeeks(d: Duration): int", category: "Date/Time", desc: "Whole weeks (all in* procs truncate towards zero)."),
  BuiltinDoc(name: "inDays", sig: "inDays(d: Duration): int", category: "Date/Time", desc: "Whole days."),
  BuiltinDoc(name: "inHours", sig: "inHours(d: Duration): int", category: "Date/Time", desc: "Whole hours."),
  BuiltinDoc(name: "inMinutes", sig: "inMinutes(d: Duration): int", category: "Date/Time", desc: "Whole minutes."),
  BuiltinDoc(name: "inSeconds", sig: "inSeconds(d: Duration): int", category: "Date/Time", desc: "Whole seconds."),
  BuiltinDoc(name: "inMilliseconds", sig: "inMilliseconds(d: Duration): int", category: "Date/Time", desc: "Whole milliseconds."),
  BuiltinDoc(name: "inMicroseconds", sig: "inMicroseconds(d: Duration): int", category: "Date/Time", desc: "Whole microseconds."),
  BuiltinDoc(name: "inNanoseconds", sig: "inNanoseconds(d: Duration): int", category: "Date/Time", desc: "Nanoseconds (an int holds about 292 years)."),
  BuiltinDoc(name: "format", sig: "format(dt: DateTime, pattern: string): string", category: "Date/Time", desc: "Format with tokens yyyy yy y MMMM MMM MM M dddd ddd dd d HH H hh h mm m ss s tt t f..fffffffff zzz zz z; quote literal text with 'single quotes' ('' is a quote)."),
  BuiltinDoc(name: "parse", sig: "parse(s: string, pattern: string, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "Parse text with the same tokens as format; a zzz in the text overrides `zone`. Raises ValueError on mismatch or an impossible date."),
  BuiltinDoc(name: "parseIso", sig: "parseIso(s: string, zone: Timezone = utc()): DateTime", category: "Date/Time", desc: "Parse ISO 8601: 2024-03-05, 2024-03-05T14:30[:15[.fff]][Z|+07:00|+0700]; a space may replace the T.")
]
""")

p.edit("src/16_runner_docs.nim", "completion/highlight: date/time type names",
r"""    "JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set", "Rune"
""",
r"""    "JsonNode", "Regex", "Process", "HashSet", "OrderedSet", "set", "Rune",
    "DateTime", "Duration", "TimeInterval", "Timezone", "Month", "WeekDay"
""")

p.edit("src/16_runner_docs.nim", "completion/highlight: date/time builtin names",
r"""    "isTitle", "isWhiteSpace", "isCombining", "validateUtf8"
  ]
""",
r"""    "isTitle", "isWhiteSpace", "isCombining", "validateUtf8",
    "now", "utcNow", "epochTime", "utc", "local", "fixedZone", "initDateTime", "initDuration", "initTimeInterval", "fromUnix", "toUnix", "inZone", "toUtc", "toLocal", "isLeapYear", "getDaysInMonth", "getDaysInYear", "getDayOfWeek", "getDayOfYear", "isoWeek", "monthNumber", "toMonth", "isNegative", "inWeeks", "inDays", "inHours", "inMinutes", "inSeconds", "inMilliseconds", "inMicroseconds", "inNanoseconds", "format", "parse", "parseIso"
  ]
""")

p.edit("src/24_repl_loop.nim", ":types hides the always-present date/time types",
r"""          if name notin ["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "Rune"]:
""",
r"""          if name notin ["int", "float", "bool", "string", "void", "JsonNode", "Regex", "Process", "Rune", "DateTime", "Duration",
                         "TimeInterval", "Timezone", "Month", "WeekDay"]:
""")

p.edit("src/22_pager_manual.nim", "manual: dates and times",
r"""  startsWith endsWith find contains count repeat toLower toUpper insert ...
  (see section 10 for every signature).
""",
r"""  startsWith endsWith find contains count repeat toLower toUpper insert ...
  (see section 10 for every signature).
  Dates and times: DateTime, Duration, TimeInterval, Timezone and the enums
  Month (mJan..mDec), WeekDay (dMon..dSun) are always available. now()
  utcNow() initDateTime(5, mMar, 2024) fromUnix(t) format(dt, "yyyy-MM-dd")
  parse(s, pattern) parseIso(s) inZone(dt, fixedZone(3600)) ... ; operators
  + - * < <= == > >= != work on them: dt + initDuration(days = 1), dt +
  initTimeInterval(months = 1), dt2 - dt1 is a Duration. Fields: dt.year
  .month .monthday .hour .minute .second .nanosecond .weekday .yearday
  .utcOffset (seconds WEST, as in Nim) .zone. echo dt prints ISO 8601.
""")

p.edit("src/22_pager_manual.nim", "manual: date/time limits",
r"""  evaluated in the caller's frame, so keep them constants.
""",
r"""  evaluated in the caller's frame, so keep them constants.
  Date/time: zones are UTC, the machine's local zone (DST aware) and fixed
  offsets only (no named zones); ord(mMar) is 2 (Nim: 3), use monthNumber;
  assigning to a DateTime field does not update the derived fields.
""")

p.edit("ARCHITECTURE.md", "revision number",
'**Revision 28** (2026-11-30). History:',
'**Revision 29** (2026-11-30). History:')

p.edit("ARCHITECTURE.md", "history entry",
'tests n166-n168. If you were given an older revision, ask the maintainer for the latest.',
'tests n166-n168;\nrev 29 = native date/time: `src/04b_times.nim`, DateTime/Duration/TimeInterval/Timezone/Month/WeekDay + 34 builtins (3, 8, 15, 17), tests n170-n176. If you were given an older revision, ask the maintainer for the latest.')

p.edit("ARCHITECTURE.md", "layout",
r"""src/04_types_ast.nim          # NType, TypeNode, Expr, Stmt, Val        — the shared vocabulary
""",
r"""src/04_types_ast.nim          # NType, TypeNode, Expr, Stmt, Val        — the shared vocabulary
src/04b_times.nim             # native date/time: types, calendar algorithms, builtin runtime (DateTime, Duration, ...)
""")

p.edit("ARCHITECTURE.md", "feature note",
r"""typing a multi-line one in the REPL (21/23 were not checked).
""",
r"""typing a multi-line one in the REPL (21/23 were not checked).
* **Date and time (`04b_times.nim`):** no new `TypeKind`/`ValKind` (R9). `DateTime`, `Duration`, `TimeInterval`, `Timezone` are `tkObject` types with a FIXED field
  layout (the code reads fields by index: DateTime = year, month, monthday, hour, minute, second, nanosecond, weekday, yearday, isDst, utcOffset, zone), `Month`/`WeekDay` are `tkEnum`
  types; all are registered in `newTypeChecker` (08), the enum members as global enum constants. The builtins (`now`, `initDateTime`, `format`, `parse`, ...) are typed in 09 from the
  `tmSigOf` table (type codes in 04b) and run in 13 through `evalTimeBuiltin`; types are compared by pointer identity, so a user type named `DateTime` does not confuse them. The
  operators `+ - * < <= == > >= !=` are lowered in 10 to the internal builtins `timeAdd/timeSub/timeMul/timeNeg/timeLt/timeLe/timeEq` (like the set operators; `>`/`>=` swap, `!=` is `not timeEq`;
  user overloads still win). `valToStr` (05) prints them (ISO 8601; Month/WeekDay print their full name) through `timeObjToStr`/`timeEnumToStr`. Calendar math is our own (proleptic
  Gregorian, any int year, Hinnant's algorithm); Nim's `std/times` supplies only the clock and the UTC offset/DST of the machine's local zone at an instant. A DateTime denotes an instant
  and keeps its zone (UTC, local, or a fixed offset); `dt + Duration` is exact time, `dt + TimeInterval` moves the calendar (months clamp, days keep the wall clock). Deviations from Nim:
  `ord(mMar)` is 2 (use `monthNumber`), `fromUnix` returns a DateTime, `Duration`/`TimeInterval` fields are visible, no named zones, assigning a DateTime field does not refresh the derived fields.
  The algorithms were checked against Python's `datetime` (every day of 0001-9999, ISO weeks, zones, month arithmetic, format round trips); the Nim code itself has not been compiled by its author (R1).
""")

p.edit("ARCHITECTURE.md", "test index",
'n166–n168 fast JSON encoder/decoder (n167–n168 are error tests).',
'n166–n168 fast JSON encoder/decoder (n167–n168 are error tests), n170–n176 date/time (n174–n175 are error tests, n176 reads the clock).')

p.edit("ARCHITECTURE.md", "work board",
r"""| Direct single-buffer JSON encoder & single-pass decoder (patch `fast-json`) | Gemini | master | 05, 13, 14 | done (rev 28, 132 tests green) |
""",
r"""| Direct single-buffer JSON encoder & single-pass decoder (patch `fast-json`) | Gemini | master | 05, 13, 14 | done (rev 28, 132 tests green) |
| Native date/time (patch `claude-native-times`) | Claude | master | 04b (new), nash, 05, 08, 09, 10, 13, 16, 22, 24 | delivered, not compiled yet |
""")

p.edit("ARCHITECTURE.md", "decision log",
r"""and avoids `std/streams` lexer overhead |
""",
r"""and avoids `std/streams` lexer overhead |
| Date/time are native object/enum values with a fixed field layout, operators lowered to internal builtins | no new TypeKind/ValKind (R9); Nim's std/times only for the clock and the local UTC offset, so DST is right and the calendar math is ours (checked against Python); an embedded or `.nash` library was rejected: the import/search path is not settled and a prelude would cost startup time |
""")

p.run()
