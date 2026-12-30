# Commands of the user's own, with arguments (tests/talks.py has gdb and npkdebug do each part behind a line of dashes).
---
define foo
print $argc
print $arg0
print $arg1
end
---
foo 1 2
---
foo
---
foo "a b" (1, 2)
---
foo 1 'c d' 3
---
foo -1 a\ b
---
define foo
print 9
end
foo
---
document foo
first line
  second line
end
help foo
---
document nosuch
end
---
show user
---
show user foo
---
show user print
---
show user nosuch
---
define
end
---
define 9x
print 1
end
9x
---
define rec
if $arg0 > 0
print $arg0
rec $arg0-1
end
end
rec 3
---
define all
echo $arg*\n
end
all 1 2  3
---
if
end
---
while
end
---
if 1 junk
print 1
end
---
define x1
if 1
print 1
end
print 2
---
x1
---
define x$y
end
---
define foo-bar
print 1
end
foo-bar
---
define e1
print 5
end
define e1x
print 6
end
e1
---
e
---
define deep
deep
end
deep
---
document
---
define x2
  print 1
    if 1
 print 2
   end
      while 0
      print 3
      end
end
show user x2
---
define x3
print "$arg0"
print $arg0x
print $argcx
echo $arg1$arg0\n
end
x3 7 8
---
define x4
echo $arg2\n
end
x4 1 2 3
---
x4 1
---
define x5 
commands 1
print 1
end
print 2
end
show user x5
---
define-prefix abc
define abc def
echo abcdef\n
end
abc def
---
abc xyz
---
show user
---
show user abc
---
define-prefix abc ghi
define abc ghi x
echo 2\n
end
abc ghi x
---
define-prefix print
---
define info zork
echo zork\n
end
info zork
---
define-prefix
---
define-prefix info
define info zork
echo zork\n
end
info zork
---
define-prefix set
---
define-prefix nosuch foo
---
define nosuch foo
end
