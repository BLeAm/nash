--path:"/home/bleamz/playground/nim/kicker/src"
--path:"jscombo/src"
--path:"oche/src"
--path:"lib/q"
--path:"nimfeedparser/src"

--define:strip
--opt:speed

if defined(arm):
  echo "Compile for ARM."
  --os:linux
  --cpu:arm
  --gcc.exe:arm-linux-gnueabihf-gcc
  --gcc.linkerexe:arm-linux-gnueabihf-gcc --dynlibOverrideAll
  --passL:"-static"
elif defined(arm64):
  echo "Compile for ARM64."
  --os:linux
  --cpu:arm64
  --gcc.exe:aarch64-linux-gnu-gcc 
  --gcc.linkerexe:aarch64-linux-gnu-gcc --dynlibOverrideAll
  --passC:"-O3 -march=armv8-a -flto"
  --passL:"-static -flto"
elif not defined(bypass):
  echo "Compile for x64."
  --passC:"-O3 -march=native -flto"
  --passL:"-flto"
