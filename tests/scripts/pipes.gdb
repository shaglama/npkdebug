# pipe, eval, source and set trace-commands.
---
pipe print 5 | sed s/5/five/
---
| echo abc\n | tr a-z A-Z
---
pipe
---
pipe print 5
---
pipe | cat
---
pipe print 5 |
---
pipe -d XX print 5|6 XX cat
---
pipe -d
---
pipe -d XX print 5
---
pipe print nosuch | cat
---
pipe print 5 | false
print $_shell_exitcode
print $_exitcode
---
pipe shell echo x | tr x y
---
| -d @@ echo a|b\n @@ cat -n
---
pipe -x print 5 | cat
---
eval "print %d + %d", 2, 3
---
eval "echo %s\n", "x"
---
eval
---
eval "print %d"
---
eval "nosuch %d", 3
---
eval 5
---
eval "define zz%d\nprint 1\nend", 5
zz5
---
source -v hello.gdb
---
source -s hello.gdb
---
source
---
source -x foo
---
set trace-commands on
print 1
if 1
print 2
end
define foo
print 3
end
foo
set trace-commands off
print 4
---
eval "echo %s \n \n", "x"
eval "echo %s\n\n", "x"
eval "echo %s  ", "x"
