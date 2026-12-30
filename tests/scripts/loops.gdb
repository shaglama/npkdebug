# if and while, and how they end.
---
define foo
# a comment

  echo   two  blanks  \n
	print 1   
if   1
end
if 1
print 2
else
end
if 1
else
print 3
end
end
show user foo
---
define outer
define inner
echo $arg0\n
end
end
outer 5
inner 6
---
define y
print $argcx
end
y 1
---
define y
print $argcx
print $arg1
end
y 1 2 3
---
define y
print "$arg1$arg01"
end
y 1 2 3
---
define y
echo $argc $arg0\n
if $argc > 1
y $arg1
end
end
y 1 2
---
define y
while 1
loop_break
echo no\n
end
echo yes\n
loop_break
end
y
---
define y
if 1
loop_continue
end
end
while $z < 3
set $z = $z + 1
print $z
y
end
---
set $z = 0
while $z < 4
set $z = $z + 1
if $z == 2
loop_continue
end
while 1
if $z == 3
loop_break
end
loop_break
end
print $z
end
---
define y
nosuch
end
if 1
y
end
print 1
---
end x
---
if 1
print 1
end x
print 2
end
---
if 1
print 1
END
end
---
if 1
  print 1
 else   
  print 2
end   
---
if 0
  print 1
 else  x
  print 2
end   
---
if (1)
print 5
end
if(1)
print 6
end
---
while(0)
end
---
set $k = 3
while $k-- > 0
if $k > 1
echo big\n
else
echo small\n
end
end
---
define dd
silent
end
dd
---
silent
---
dont-repeat
---
loop_continue
---
define kk
print $arg0
end
kk {1,2}
kk 1+2
kk "x y"
kk (1, 2)
kk 1 + 2
---
set $x = 5
while $x > 0
set $x = $x - 1
if $x == 2
loop_continue
end
print $x
end
define q
dont-repeat
print 5
end
q
while $x < 3
  # comment

  set $x++
  print $x
end
if $x
  print "yes"
end
if 2.5
  print "float"
end
if "s"
 print "str"
end
if (char*)0
 print "ptr"
end
echo done\n
---
if 1
print 1
else
print 2
else
print 3
end
---
while 1
print 1
if 1
loop_break
end
end
loop_break
print 3
