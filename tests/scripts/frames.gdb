# The same command in each frame.
---
frame apply all print $pc
---
break leaf
run
define zork
print n
end
frame apply 1 zork
---
define z2
bt 1
frame apply all -q print 1
end
z2
---
frame apply 1 echo hello
---
frame apply 1 -s nosuch
---
frame apply 1 nosuch
---
frame apply 1 -c nosuch
print 5
---
frame apply all -s print n
---
frame apply 1 -c -s print n
---
frame apply all -c print n
---
frame apply 2 up
frame
---
frame apply 1 -- print -pretty -- 1
---
frame apply all -z print 1
---
frame apply all -q
---
frame apply -q print 1
---
frame apply 0 print 1
---
frame apply 5 print 1
---
frame apply -5 print 1
---
frame apply n+1 print 1
---
frame apply 1+1 print 1
---
frame apply $_ print 1
---
frame apply level
---
frame apply level 0
---
frame apply level 0 1 print n
---
frame apply level 0 1-5 print 1
---
frame apply level 5 print 1
---
frame apply level x print 1
---
frame apply level -1 print 1
---
frame apply level 1-0 print 1
---
faas
---
faas nosuch
---
frame apply all info frame
---
frame apply all -q finish
frame
---
frame apply 1 continue
---
faas print doubled
---
taas print n
---
tfaas print n
---
taas
---
tfaas
---
thread apply all -s frame apply all -s print n
---
thread apply all tfaas print n
---
frame apply all -past-main off -q print 1
---
frame apply all p 1
---
info stack 1
---
info stack
---
where
---
bt -frame-info short-location
---
frame apply all -frame-info location print 1
---
frame apply all -frame-arguments none print 1
---
frame apply all -frame-info source-line print 1
---
frame 1
frame apply all print 1
frame
---
frame 1
frame apply 1 nosuch
---
frame
---
frame 0
frame apply all -q next
frame
---
delete
continue
