--path:"/home/bleamz/playground/nim/kicker/src"
--path:"jscombo/src"
--path:"oche/src"
--path:"lib/q"
--path:"nimfeedparser/src"

if defined(arm):
  --os:linux
  --cpu:arm
  --gcc.exe:arm-linux-gnueabihf-gcc
  --gcc.linkerexe:arm-linux-gnueabihf-gcc --dynlibOverrideAll
  --passL:"-static"

if defined(arm64):
  --os:linux
  --cpu:arm64
  --gcc.exe:aarch64-linux-gnu-gcc 
  --gcc.linkerexe:aarch64-linux-gnu-gcc --dynlibOverrideAll
  --passL:"-static"

