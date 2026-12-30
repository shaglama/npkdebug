# What's done in front of a command and behind it.
---
define hook-stop
echo hookstop\n
end
define hookpost-stop
echo poststop\n
end
break leaf
run
---
define hook-echo
print 1
end
echo abc\n
echo def\n
---
define hookpost-echo
print 2
end
echo abc\n
echo def\n
---
define hook-print
print 1
end
print 5
---
define hook-info
echo hi\n
end
info breakpoints
---
define foo
echo foo\n
end
define hook-foo
echo before\n
end
define hookpost-foo
echo after\n
end
foo
---
foo 1
---
define foo
echo foo2\n
end
foo
---
define hook-p
echo hp\n
end
print 4
p 5
---
define hook-next
echo hn\n
end
next
---
define hook-continue
echo hc $_exitcode\n
end
continue
---
define hook-bt
nosuch
end
bt
---
define hook-
end
---
define hook-info locals
end
---
show user hook-stop
---
define hook-nosuchcmd
end
---
define hookpost-print
print nosuch
end
print 4
---
document hook-stop
aaa
end
help hook-stop
---
set $z = 0
define y
if 1
loop_continue
end
echo behind\n
end
while $z < 3
set $z = $z + 1
print $z
y
echo after\n
end
---
define y
if 1
loop_break
end
echo behind\n
end
y
echo next\n
---
set $z = 0
while $z < 3
set $z = $z + 1
y
echo after\n
end
---
if 1
loop_break
echo x\n
end
echo y\n
---
define-prefix pp
define pp aa
echo aa\n
end
define hook-pp aa
echo hh\n
end
---
define pp hook-aa
echo ha\n
end
pp aa
---
define info hook-line
echo hil\n
end
info line leaf
---
define show hookpost-args
echo hsa\n
end
show args
---
define set hook-args
echo hset\n
end
set args 1
---
define set hook-var
echo hsetvar\n
end
set var $a = 1
set $a = 1
---
define mm
echo mm\n
nosuch
end
define hook-echo
nosuch
end
echo x\n
---
define hook-echo
end
define hookpost-echo
nosuch
end
echo x\n
echo y\n
---
define hookpost-echo
end
---
help mm
---
info pp
---
document mm
one
   two
 

three
end
help mm
---
document mm
end
help mm
---
show user pp aa
---
show max-user-call-depth
set max-user-call-depth 5
define rr
echo $arg0
rr $arg0
end
rr 1
---
set max-user-call-depth unlimited
show max-user-call-depth
---
define hook-stop
echo stop $argc\n
end
define abc
echo $argc
echo \$argc
end
abc 1 2 '3 4' "5 6" 7
---
define ee
echo \n
	  echo tab\n
end
ee
show user ee
---
define long
print $arg10
print $arg1
print $arg11
end
long 0 1 2 3 4 5 6 7 8 9 10
---
define hook-echo
silent
end
