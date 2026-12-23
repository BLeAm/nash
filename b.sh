for N in 100000 200000 400000; do
for M in param varparam global; do
  { echo 'var s = "x"'
    echo "while s.len < $N: s = s & s"
    case $M in
      param)    echo 'proc at(t: string, i: int): string = t[i]'; CALL='at(s, i)';;
      varparam) echo 'proc at(t: var string, i: int): string = t[i]'; CALL='at(s, i)';;
      global)   echo 'proc at(i: int): string = s[i]'; CALL='at(i)';;
    esac
    echo 'var n = 0'
    echo 'for i in 0 ..< 20000:'
    echo "  if $CALL == \"x\": n += 1"
    echo 'echo n'
  } > /tmp/sp.nash
  echo "== $M N=$N"; ( TIMEFORMAT=%Rs; time /repos/nsh/nash /tmp/sp.nash )
done; done
