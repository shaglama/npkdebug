# Commands about threads.
---
info threads
---
thread
---
thread 1
---
thread x
---
thread apply all print 1
---
thread apply 1 print 1
---
thread name x
---
thread find x
---
break look
run
info threads
---
thread
---
thread 1
---
thread 2
---
thread 9
---
thread 1.2
---
thread 2.1
---
thread x
---
thread 1 2
---
thread 1x
---
thread $_thread
---
thread 1+1
---
thread 0
---
thread -1
---
thread name bob
info threads
thread name
info threads 2
---
thread name a b c
info threads
---
thread find thr
---
thread find LWP
---
thread find Thread 0x
---
thread find a b
---
thread find [
---
thread find
---
print $_thread
print $_gthread
print $_inferior
print $_inferior_thread_count
---
info threads 1
---
info threads 1 2
---
info threads 1-2
---
info threads 5
---
info threads x
---
info threads -gid
---
info threads -stopped
---
info threads -running
---
info threads -x
---
info threads 1.1
---
info threads 1.*
---
info threads $_
---
info threads 2-1
---
thread apply 1 2 -q print $_thread
---
thread apply 1-2 print $_thread
---
thread apply 1.1-2 print $_thread
---
thread apply 1.* print $_thread
---
thread apply * print $_thread
---
thread apply all -ascending bt 1
---
thread apply all bt 1
thread
---
thread apply
---
thread apply 1
---
thread apply 1-
---
thread apply 1-x print 1
---
thread apply x print 1
---
thread apply 2-1 print 1
---
thread apply 0 print 1
---
thread apply -1 print 1
---
thread apply 9 print 1
---
thread apply 1 9 print 1
---
thread apply 8-9 print 1
---
thread apply 1 -c -s print 1
---
thread apply 1 nosuch
---
thread apply all -c nosuch
---
thread apply all -s nosuch
---
thread apply all -s
---
thread apply all
---
thread apply all -x print 1
---
taas nosuch
---
thread apply $_thread print 1
---
thread apply 1 frame 1
thread
frame
---
thread apply 1 thread 2
thread
---
thread 1
frame function main
thread 2
thread 1
---
up
thread 2
frame
thread 1
frame
---
frame 1
thread apply 2 print 1
frame
---
thread 1
frame 1
info threads
frame
---
thread 2
up
info threads
thread
frame
---
thread 1
thread apply all -q frame 1
frame
---
kill
info threads
---
thread
