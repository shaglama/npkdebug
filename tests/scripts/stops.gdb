# Commands of breakpoints, also when they let the program go on.
---
break leaf
commands
print 1
end
run
print 2
define go
continue
print 3
end
go
print 4
if 1
continue
print 5
end
commands 1
silent
print 6
continue
print 7
end
continue
print 8
---
delete
kill
---
break leaf
commands
silent
print n
end
break leaf
commands
print n+100
end
run
---
commands 1 2
print 1
continue
end
info breakpoints
---
commands 2
silent
print 7
end
continue
---
delete
tbreak leaf
commands
print 55
end
continue
info breakpoints
---
dprintf leaf,"n %d\n", n
commands
print 3
end
info breakpoints
---
commands 77
print 1
end
---
commands nosuch
print 1
end
---
commands 1-9
print 1
end
---
commands $_
print 1
end
info breakpoints
---
delete
commands
print 1
end
---
break two
commands
finish
print 5
end
continue
---
break many
commands
python
x = 1
end
print 5
end
info breakpoints
---
commands
  silent
  if $argc
  print 5
end
end
info breakpoints
---
break half
commands
bt
up
info locals
end
continue
---
commands
end
info breakpoints
---
delete
kill
---
define hook-stop
echo hs\n
end
break leaf
run
---
delete
break half
continue
---
info breakpoints
---
break leaf
commands
source hello.gdb
print 7
end
run
---
commands 8
define uu
print 77
end
uu
continue
end
continue
---
break leaf if n == 1
commands
print 1000
end
commands 8
end
commands 9
printf "%d\n", n
commands 9
print 6
end
end
run
continue
---
info breakpoints
---
delete
kill
---
break leaf
commands
print half(3.0)
print 5
end
run
---
define hook-stop
echo hs\n
end
delete
continue
---
define cc
break leaf
commands
print $arg0
silent
print n
end
end
cc 7
info breakpoints
run
---
display n
next
continue
---
delete
tbreak two
commands
silent
print x
end
continue
---
break many
commands
if 1
silent
end
print 8
end
continue
---
break half
commands
silent
nosuch
end
continue
print 3
---
print 4
---
delete
break calls.c:38
commands
stepi
print 10
stepi
end
run
print $_
---
delete
kill
rbreak ^tw
commands
print 1
end
rbreak ^m
commands
silent
bt 1
continue
end
info breakpoints
run
