"""Long talks for tests/commands.py: each is had in one session with gdb and with npkdebug, and every answer is compared.

A talk is a program and what's said to the debugger, one command after the other, so that an answer may depend on those
before it. The number in front of a value isn't compared, for gdb uses one up for an answer that it then can't give.
"""
import atexit
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import threading

import harness

ONE_AT_A_TIME = threading.RLock()


def once(make):
    """Makes something when it's first wanted, and gives the same to all that ask later, also if they ask at the same time."""
    made = []

    def ask():
        with ONE_AT_A_TIME:
            if not made:
                made.append(make())
            return made[0]
    return ask


@once
def own_folder():
    """For files that a talk needs. Each run of the tests has one of its own, for others may be at the same talks."""
    (harness.ROOT / "build/tmp").mkdir(parents=True, exist_ok=True)
    folder = tempfile.mkdtemp(prefix="npkdebug-talks-", dir=harness.ROOT / "build/tmp")
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    return pathlib.Path(folder)

KINDS = """a_char a_schar a_uchar a_short a_ushort an_int an_uint a_long a_ulong a_llong a_ullong a_big a_ubig a_bool a_float a_double a_ldouble a_quad
a_half a_cfloat a_cdouble an_i8 an_u8 an_i64 a_size a_diff a_wide a_c16 a_c32 a_c8 wide_text text16 text32 wide_pointer a_const a_volatile both const_pointer to_const
texts restricted an_atomic to_pointer to_nothing nothing to_array array_of_pointers cube lines none to_function no_words many_words gives_pointer gives_function functions
takes_function a_nameless a_tagged a_number a_row a_handler a_count a_text a_negative a_huge some_bits no_bits all_bits loose one_only an_outer to_outer an_empty
to_unknown an_alone a_packed some_holes a_vector ints_vector a_wrapped special wide_special halves quads bytes signed_bytes bools same points many_points no_end long_text
odd runs sum main""".split()
VALUES = """s us i u l ul big yes sc uc c nl f d ld tiny whole inf nan blue odd rw text none words same zeros matrix varying padded full all here unnamed n1 pi ppi
nowhere counter all.p all.b all.u all.name all.head all.f v""".split()
# A setting, and what puts it back
LOOKS = [("elements 4", "elements 200"), ("repeats 3", "repeats 10"), ("pretty on", "pretty off"), ("array on", "array off"), ("array-indexes on", "array-indexes off"),
         ("max-depth 1", "max-depth 20"), ("max-depth 0", "max-depth 20"), ("address off", "address on"), ("symbol off", "symbol on"), ("null-stop on", "null-stop off"),
         ("union off", "union on"), ("characters 5", "characters elements"), ("elements 0", "elements 200"), ("repeats 0", "repeats 10"), ("elements 1", "elements 200")]


def kinds():
    yield from ["break nothing", "run"]
    for letter in ["", *("/" + c for c in "xduotazcfs")]:
        yield from (f"output{letter} {v}" for v in KINDS)
    for letter in ("", "/x"):
        for v in KINDS:
            yield from (f"output{letter} " + form.format(v) for form in ("&{}", "*{}", "*&{}", "{}+1", "sizeof({})", "-{}", "!{}", "{}==0", "{}[1]", "&{}[1]", "(long){}", "(char){}", "(float){}"))
    for command in ("whatis", "ptype"):
        yield from (f"{command} {v}" for v in KINDS)
    yield from ('print U"\\x110000" U"a"', 'print U"\\x110000" U"77"', 'print U"\\x110000" U"g"', 'print L"\\x80" L"7"', 'print L"\\xd800" L"F"', 'print u"\\0018"')


def looks():
    yield from ["break nothing", "run"]
    for there, back in LOOKS:
        yield f"set print {there}"
        yield from (f"output {v}" for v in KINDS)
        yield f"set print {back}"


def values():
    yield from ["break show", "run", "up"]
    for letter in ["", *("/" + c for c in "xduotazcfs")]:
        yield from (f"output{letter} {v}" for v in VALUES + "&i &d &all &matrix &words &counter *pi *text *words@2 *all.head all.p[1] *all.f same[3]@4 (char)c -s sc+1".split())
    for bits in "abc":
        yield from (f"print{f} all.b.{bits}" for f in ["", *("/" + c for c in "xdutzocfa")])
    for there, back in LOOKS:
        yield f"set print {there}"
        yield from (f"print {v}" for v in VALUES)
        yield f"set print {back}"
    yield "set print nibbles on"
    yield from (f"print/{c} {v}" for c in "xtz" for v in VALUES)
    yield "set print nibbles off"
    yield from CHANGES


CHANGES = """set $s = "abc" ;; print $s ;; print sizeof($s) ;; set $a = matrix ;; print $a ;; print sizeof($a) ;; set $b = all ;; print $b.p[1].x ;; print $b.p[1].x = 9 ;; print $b.p
print $b.b.a = 2 ;; print $b.b ;; print sizeof($b) ;; print $c = here ;; print $c.x = 3 ;; print here ;; whatis $c ;; print i = 7 ;; print *pi ;; print all.name = "x"
print all.p[0] = here ;; print all.p[0] = all.p[1] ;; print all.p ;; print d = 1 ;; print f = 0.1 ;; print c = 300 ;; print yes = 5 ;; print us = -1 ;; print big = 1 ;; print text = 0
print words[1] = words[0] ;; print matrix[0] = matrix[1] ;; print matrix ;; print blue = RED ;; print blue = 7 ;; print *pi = 1 ;; print pi++ ;; print *pi ;; print ++pi ;; print --pi
print pi-- ;; print pi ;; print i-- ;; print d++ ;; print d ;; print ++d ;; print all.b.c = 100 ;; print all.b ;; print all.b.a++ ;; print all.b.a ;; print matrix[1][2]++ ;; print sc = 200
print all.b.a = 9 ;; print v = 4 ;; print none = 5 ;; print 5 = i ;; print &i = 0 ;; print $rax = 5 ;; print $rax ;; print $eax = 6 ;; print $rax ;; print $al = 7 ;; print $ah = 1 ;; print $rax ;; print $ax
print $pc = $pc ;; print $sp == $rsp ;; print $eflags ;; print $eflags = 1 ;; print $eflags |= 4 ;; print $eflags & 1 ;; print $xmm0.v4_float[1] = 1.5 ;; print $xmm0 ;; print $xmm0.uint128
print $st0 ;; print $st0 = 1.5 ;; print $st0 ;; print $mxcsr ;; print $fctrl ;; print/x $xmm0 ;; print $cs ;; print/x $ds ;; print $fs_base == 0 ;; whatis $fs_base ;; print $nosuch = 1
print $nosuch ;; print $rax@2 ;; print &$rax ;; print *&i ;; print &*pi ;; print &all.b.a ;; print &all.b ;; print *&all.b ;; print sizeof(all.b.a) ;; print varying ;; print sizeof(varying)
whatis varying ;; print &varying ;; print varying[1] ;; print *varying@2 ;; ptype varying ;; info locals ;; info args ;; info frame ;; bt ;; up ;; down ;; down ;; info locals ;; info args
frame ;; frame 1 ;; frame 9 ;; info locals i ;; info locals -t int ;; info locals -q nosuch ;; info locals nosuch""".replace("\n", " ;; ").split(" ;; ")


def memory():
    yield from ["break show", "run", "up"]
    for letter in "xduotzacfs":
        for size in ("", "b", "h", "w", "g"):
            yield from (f"x/{letter}{size} {place}" for place in ("matrix", "&counter", "&d", "&f", "text", "&uc"))
            yield from (f"x/5{letter}{size} matrix", "x", "x/2", "print $_", "print $__")
    yield from """x/s text ;; x/2s words[0] ;; x ;; x/s 0 ;; x/2x 0 ;; x/0x matrix ;; x/-2dw &matrix[1] ;; x/-2dw ;; x main ;; x/x main ;; x/2wx all ;; x all.p ;; x all.p[0] ;; x i ;; x/3uh &us
x/3uh ;; x/c text ;; x/20c text ;; x/8xb &matrix ;; x/9xb &matrix ;; x/17xh &zeros ;; x/9xw &zeros ;; x/s words ;; x/4s text ;; set print elements 5 ;; x/s text ;; x ;; x/ws text""".replace("\n", " ;; ").split(" ;; ")


def nothing_much():
    """No piece of memory at all, and what comes behind it."""
    yield from "x/0x matrix ;; x ;; x/0i main ;; x/0xb matrix ;; print $_ ;; print $__ ;; x/2xb matrix ;; x/0xb ;; x ;; x/0a $sp ;; x/0s bytes ;; x ;; output/x 0 ;; echo".split(" ;; ")


def expressions():
    yield from (f"print {e}" for e in EXPRESSIONS)
    for letter in "xduotacfsz":
        yield from (f"print/{letter} {e}" for e in """5 -5 0 300 'a' 1.5 -1.5f 5ul -1l counter &counter matrix words words[0] main &main RED GREEN (char)-3 (short)-2 (_Bool)1 "abc" (char*)0 1.5l $x
(unsigned char)200 (__int128)-5 *(struct point*)&matrix""".split())
    for command in ("whatis", "ptype"):
        yield from (f"{command} {e}" for e in TYPES)


EXPRESSIONS = r"""sizeof int|sizeof unsigned long|sizeof char|sizeof char*|sizeof (int)|sizeof (int)+1|sizeof &all|sizeof all|sizeof nosuch|_Alignof(int)|alignof(int)|sizeof struct pair|sizeof(sizeof(int))|"\0012"|"a\0"|"\00182"|"\1a9"|"x\0007"|1+2*3@2|1.0/3|1.0f/3|1.0l/3|10%3.0|1<<40|1<<-1|5>>-1|-5>>-1|1>>33|1<<31|1u<<31|-1>>1|5/-2|-5%3|5%-3|-9223372036854775807-1|9223372036854775808|18446744073709551615|18446744073709551616
0xffffffffffffffff|0x80000000|2147483648u|0777|09|0x|0xg|1ulll|1lu|1llu|1zu|1uu|0b12|0d12|1.5f|1.5l|1e400|1e-400|.5|5.|1.e3|0x1p4|0x1.8p1|1.2.3|1..2|1x|08.5|1e|1.5ff|'\101'|'\x41'|'\e'|'\q'|'\''|'"'|''|'a
'\n|"a" "b"|"\x41\102\t"|L"ab"|L'x'|u'x'|"abc"[1]|"abc"[5]|sizeof(1)|sizeof 1.0|sizeof(char)|_Alignof(int)|_Alignof(double)|1==1.0|1.5<2|1<2<3|!0|!1.5|~1.5|-1.5|+1|-'a'|'a'+1|'a'<'b'|1?2:3|0?2:3.5|1,2
(1,2),3|1||nosuch|0&&nosuch|((((1))))|(1|1)|1)|[1]|1[2]|*1|&1|&&1|1++|++1|1=2|$x=5|$x|$x+1|$x++|$x|$_|$__|$1|$rip|$rax|$pc|$sp|$eflags|$xmm0|$ymm0|$foo|$foo==1|$_strlen("abc")|$_isvoid($z)
$_streq("a","b")|$_gdb_setting("height")|$_as_string(5)|(char)65|(char)300|(short)-1|(unsigned)-1|(unsigned char)200|(signed char)200|(float)1|(double)1/3|(long double)1/3|(int)1.9|(int)-1.9|(char*)0
(char*)-1|(void*)5|(int*)16|(struct point*)0|(struct point)0|(int[2])0|(void)0|(enum color)5|(enum color)1|(_Bool)5|(bool)5|(int)(char)200|(long)1ul|(long)1e20|(nosuch)1|(int|int|unsigned int|struct
struct nosuch|union nosuch|enum nosuch|struct point|1 2|1 +|* |1@|1@2|counter@2|counter@0|counter@-1|counter@1.5|counter|&counter|*&counter|&*&counter|counter+1|counter==41|counter++|counter=5|matrix|matrix[1]
matrix[1][1]|&matrix[1]|&matrix[1][2]|*matrix|**matrix|matrix+1|*(matrix+1)|matrix[5]|matrix[0]==matrix[1]|&matrix|sizeof(matrix)|matrix * 2|-matrix|!matrix|matrix && 1|1[matrix]|main|&main|*main|**main
main+1|-main|main == 0|sizeof(main)|(int)main|show|add==add|words|words[0]|words[2]|*words|&words[1]|words[0][0]|words[1][2]|RED|GREEN|RED+1|RED==0|RED + RED|(enum color)2|F_READ|F_READ+0|F_READ&1
F_READ | F_WRITE|(enum flags)3|(enum flags)8|(enum flags)-1|F_WRITE==2|F_WRITE = 3|counter.x|counter->x|counter[1]|main.x|sizeof(struct everything)|&((struct everything*)0)->head|((struct everything*)0)->head
(struct node*)&counter|*(struct point*)&matrix|((struct point*)&matrix)->y|((struct point*)&matrix)[1]|{int}&counter|{char}&counter|{struct point}&matrix|{short[2]}&counter|{int*}&words|(char*)5 - (int*)3
(int*)16 - 1|1 - (int*)16|(int*)16 * 2|~(int*)16|(int*)16 == 16|(void*)16 + 1|*(void*)16|(int*)16 == 1.5|1e10|1e16|1e17|123456789.0|1e15|0.1+0.2|1/3.0f|2.5e-5|1e-5|0.0001|1000000.0f|-0.0|0.0/0.0|1.0/0|(unsigned char)1 - 2|&matrix[1][2] - &matrix[0][0]|0 && *(int*)0|1 && *(int*)0|1 || *(int*)0|0 || *(int*)0
-1.0/0|1%0|1/0|5 / 0.0f""".replace("\n", "|").split("|")
TYPES = """1|1u|1l|1ul|1ll|1ull|2147483648|0xffffffff|1.0|1.0f|1.0l|'a'|"abc"|1==2|1+1l|1+1u|1u+1l|(char)1+(char)1|(short)1*(short)1|-(char)1|!1|1.0f+1|1.0f+1.0|1.0f+1.0l|1.0f+1ul|1<<2l|1l<<2|1?2:3l|1,2l
sizeof(int)|_Alignof(int)|int|int*|int**|int[3]|int[3][4]|int(*)(int)|int(*)(int,char*)|int(int)|int(*)[3]|int*[3]|unsigned|unsigned char|signed char|short|long long|unsigned long long|long int|long double
char const*|const char*|char*const|volatile int|const volatile int*|struct point|struct point*|union number|enum color|enum flags|place|operation|struct everything|struct node|struct bits|counter|&counter
matrix|matrix[0]|&matrix|&matrix[0][0]|matrix+1|words|*words|main|&main|*main|add|add(1,2)|show|RED|RED+1|$x|$rip|$rax|$eax|$al|$eflags|$sp|$cs|$st0|$xmm0|$1|(place*)0|((place*)0)->x|*(place*)0
&((place*)0)->x|{int}0|{place*}0|nosuch|struct nosuch|int nosuch|1 2|typeof(1)|typeof(counter)|void|void*|_Bool|bool|__int128|size_t|int&|counter=5|counter++|counter@3|words@2|(int)|((int))""".replace("\n", "|").split("|")


def places(last):
    def talk():
        yield from (f"break {n}" for n in range(1, last))
        yield from """info breakpoints ;; delete ;; tbreak main ;; info breakpoints ;; break +1 ;; break -1 ;; break 9999 ;; break nosuch ;; break main:1 ;; break nosuch.c:1 ;; break *main ;; break *main+4
info breakpoints ;; clear main ;; delete 1-3 ;; disable 200 ;; enable once 2 ;; info breakpoints 1 ;; break main thread 9 ;; break main if nosuch ;; break main foo ;; condition 9 1 ;; ignore 9 1 ;; ignore
condition ;; delete 5-3 ;; clear nosuch ;; break -function main ;; break -line 9999 ;; break -function nosuch ;; tbreak main if 1 == 2 ;; info breakpoints""".replace("\n", " ;; ").split(" ;; ")
    return talk


def words():
    """What goes wrong with numbers of breakpoints, formats and signals."""
    yield from (line for line in WORDS.strip().split("\n"))


WORDS = r"""
break leaf
break down
delete x
delete 1x
delete 0
delete -1
delete $x
disable 1x
disable 1.5
disable 9.1
disable 1.1
info breakpoints
enable 1.1
enable 1-2
enable 0
enable once
enable once x
enable count x 1
enable count 1
enable delete 9
condition x 1
condition 1x 1
condition 0 1
condition $x 1
ignore x 1
ignore 1
ignore 1 x
ignore 1 -5
ignore 1 1+1
info breakpoints 1 2
info breakpoints 1-2
info breakpoints 9
info breakpoints x
info breakpoints 1.1
clear
clear 1
break leaf thread 1
break leaf thread x
break leaf if
break leaf if(1)
break leaf if 1 thread 1
tbreak
hbreak leaf
thbreak leaf
info breakpoints
dprintf leaf
dprintf leaf,
dprintf leaf,x
dprintf leaf,"a %d",1
dprintf
dprintf ,"x"
info breakpoints
printf
printf x
printf "x
printf "a%d\n"
printf "a%d\n",1,2
printf "a%q\n",1
printf "%s\n","abc"
printf "%5s|%-5s|%.2s|\n","abc","abc","abc"
printf "%c%c\n",65,'b'
printf "%x %X %#x %o %#o\n",255,255,255,8,8
printf "%5d|%-5d|%05d|%+d|% d\n",1,2,3,4,5
printf "%f %e %g %.3f %10.2f|\n",1.5,1.5,1.5,1.5,1.5
printf "%lu %ld %lld\n",1,2,3
printf "%hd\n",70000
printf "%p %p\n",0,16
printf "%%\n"
printf "\101\n"
printf "\t\"q\"\\\n"
printf "%d %s\n",1
printf "%s\n",1
printf "%s\n",0
printf "%V\n",1+1
printf "%d\n",1.7
printf "%f\n",1
printf "%c\n",0
printf "%d" 1
printf "%d",
printf "%i\n",-5
printf "%u\n",-5
printf "%llx\n",-1
printf "%zd %zu\n",1,2
printf "%Lf\n",1.5l
printf "%5c|\n",65
printf "%.10d|%.0d\n",5,5
info signals 1
info signals SIGINT
info signals 16
info signals foo
handle SIGUSR1
handle SIGUSR1 nostop
info signals SIGUSR1
handle 1-3 noprint
info signals 2
info signals 3
handle SIGUSR1 foo
handle all nostop
info signals SIGSEGV
info signals SIGTRAP
handle SIGINT nostop
handle SIGUSR1 nopass stop
info signals SIGUSR1
handle 14 stop print
info signals 14
info signals
handle
handle foo
handle 99 stop
signal 5
signal
info program
"""


def by_instructions(start, count, *asked, only_stack=False):
    """From a place on by single instructions, with the whole stack after each: every rule for the stack counts, and every list of places."""
    def talk():
        yield from [f"break {start}", "run", "delete"]
        for _ in range(count):
            yield from ["stepi", "bt", *([] if only_stack else ["info locals"]), *asked]
    return talk


def by_lines(start, count, *how):
    def talk():
        yield from [f"break {start}", "run", "delete"]
        for i in range(count):
            yield from [how[i % len(how)], "bt 3", "info args"]
    return talk


def addresses(program):
    """The line of each address of the code."""
    def talk():
        dump = subprocess.run(["readelf", "-SW", harness.build(program)], capture_output=True, text=True, check=True).stdout
        begin, size = (int(x, 16) for x in re.search(r"\] \.text +PROGBITS +([0-9a-f]+) [0-9a-f]+ ([0-9a-f]+)", dump).groups())
        yield from (f"info line *{a:#x}" for a in range(begin, begin + size))
    return talk


def scopes():
    """Every line of a program with names that hide others, and what each name means there."""
    yield from ["break nested", "run"]
    for _ in range(16):
        yield from ("print level ;; whatis level ;; print calls ;; whatis number_t ;; whatis (number_t)1 ;; print FIRST ;; print SECOND ;; print THIRD ;; print (enum inner)20 ;; print pair ;; whatis struct pair"
                    " ;; ptype struct pair ;; print i ;; print only_here ;; print small ;; print big ;; print main::big ;; print nested::small ;; print nested::calls ;; print nested::only_here ;; print 'scopes.c'::level ;; print ::level"
                    " ;; info locals ;; info args ;; up ;; info locals ;; print level ;; print big ;; print fast ;; print fixed_row ;; whatis fixed_row ;; ptype fixed_row ;; print &fixed_row[2] - &row[0][0] ;; whatis &fixed_row"
                    " ;; whatis &fixed_row[1] ;; print sizeof(number_t) ;; print $_ ;; down ;; next").split(" ;; ")


def folded():
    """Functions that are folded into others: where they are, what stops there and what the stack looks like."""
    names = ["inner", "middle", "both", "alone", "first", "second", "again", "main"]
    for name in names:
        yield from (f"list {name} ;; info line {name} ;; break {name} ;; tbreak folded.c:{name} ;; info breakpoints ;; delete ;; print {name} ;; ptype {name} ;; whatis {name} ;; print &{name} ;; print sizeof({name}) ;; print *{name} ;; info symbol {name}"
                    f" ;; list {name}, ;; list {name},{name}").split(" ;; ")
    for name in names:
        yield from [f"break {name}", "run", *["bt", "info frame", "c"] * 9, "kill", "delete"]
    for name in names:
        yield from ["break first", "run", "delete", f"until {name}", "bt", f"advance {name}", "bt", f"clear {name}", f"advance {name}", "bt", "kill"]
    yield from ["break sink", "break 8", "run", "bt", "c", "bt", "up", "info locals", "finish", "bt", "kill"]


def registers():
    """Registers by name, in groups and in every frame; the unit for floating point; the signal's data."""
    yield from ["info registers rip", "info float", "info vector", "info all-registers", "print $_siginfo", "ptype $_siginfo", "ptype deep", "ptype deep.u", "ptype deep.u.f", "ptype deep.u.f.e", "ptype unnamed_t", "ptype to_none", "ptype/o struct outer", "ptype/ox unnamed_t", "ptype/o quick", "ptype/o int", "ptype/o struct named", "whatis deep.u", "print deep",
                *(f"{how} {what}" for what in ("both_ways", "to_steady", "*to_steady", "quick", "quicks", "&quick", "steady_t", "quick_t") for how in ("ptype", "whatis", "print sizeof"))]
    yield from ["break put", "run"]
    names = "rbx rip eflags|rax foo rbx|$rip|al ax eax ah|xmm0|st0|pc sp fp ps|general|gen|float|system|vector||all|mmx|sse|save|restore|$|mm0|ymm1h zmm1h|s|pl3_ssp|rip,rax|cs fs_base k0|mxcsr fctrl fstat ftag|RIP|_siginfo|$ rip"
    yield from (f"info registers {n}".strip() for n in names.split("|"))
    yield from ["info all-registers rip foo", "info all-registers", "info vector", "info vector rip", "info float", "up", "info registers", "info registers rip", "info registers xmm0", "info float", "down", "delete"]
    for _ in range(5):
        yield from ["continue", "info float", "info registers float", "print $st0", "print $_siginfo", "print $_siginfo._sifields._sigfault", "print $_siginfo.si_code"]
    yield from ("print $ftag=0x1234 ;; print $ftag ;; print $fctrl=0x12345 ;; print $fop=0xffff ;; print $fstat=-1 ;; print $fiseg=-1 ;; print $foseg=-1 ;; print $fioff=-1 ;; info registers float ;; info float ;; print $st0=1.5 ;; info registers st0"
                " ;; ptype $_siginfo ;; whatis $_siginfo ;; whatis $_siginfo._sifields._sigfault._bounds ;; print sizeof($_siginfo) ;; print &$_siginfo ;; print $_siginfo.si_signo=3 ;; print $_siginfo.si_signo ;; print $_siginfo._sifields._sigfault.si_addr=5 ;; print $_siginfo._sifields._pad[3]=7 ;; print $_siginfo._sifields._sigchld"
                " ;; print $_siginfo._sifields ;; print/x $_siginfo._sifields._kill ;; print $_siginfo=1 ;; set $s=$_siginfo ;; print $s.si_code ;; print &$s ;; print $s.si_code=3 ;; ptype $_siginfo._sifields._sigchld ;; whatis $_siginfo._sifields._pad"
                " ;; print $_strlen ;; whatis $_strlen ;; print $_strlen=5 ;; print $_strlen ;; print *$_streq ;; print $_strlen+1 ;; print $nothing(1) ;; print 1.5(1) ;; print deep(1) ;; ptype $nothing(1) ;; print $_thread=1 ;; print $_thread"
                " ;; print $_inferior_thread_count ;; print $_linker_namespace_count ;; print $_colorsupport ;; set $Z=1 ;; set $a=2 ;; show convenience ;; kill ;; print $_siginfo ;; print $_linker_namespace ;; print 5(1)").split(" ;; ")


def names():
    """Static names that several files have, from inside of each and from outside."""
    asked = ("print counter ;; print &counter ;; print helper ;; print 'parts_one.c'::counter ;; print 'parts_two.c'::counter ;; print 'parts.c'::helper ;; print common ;; print known_here ;; whatis known_here ;; ptype known_here ;; print not_known_here"
             " ;; ptype not_known_here ;; whatis in_a_header ;; ptype struct shared ;; ptype struct only_declared ;; print sizeof(struct only_declared) ;; info symbol helper ;; print calls ;; print helper::calls ;; whatis helper").split(" ;; ")
    # Alone, gdb takes the names in an order that nobody meant
    yield from ["maint set worker-threads 4", f"file {harness.build('parts-again')}", *asked]
    yield from ["break one", "break two", "break in_a_header", "break helper", "info breakpoints", "run"]
    for _ in range(9):
        yield from [*asked, "bt", "up", *asked, "continue"]


def libraries():
    """A library that comes and goes."""
    asked = "print plugin_entry ;; print plugged ;; info line plugin_entry ;; list plugin_entry ;; info symbol plugin_entry ;; whatis plugged ;; info breakpoints".split(" ;; ")
    yield from [*asked, "set breakpoint pending on", "break plugin_entry", "break plugin.c:4", "catch load", "catch unload plug", f"run {harness.build('plugin.so')}"]
    for _ in range(12):
        yield from ["bt", *asked, "continue"]


def elsewhere():
    """Variables that the program only declares, for a library has them."""
    asked = "print stdout ;; whatis stdout ;; ptype stdout ;; print &stdout ;; print stdout->_fileno ;; print *stdout->_IO_read_ptr@2 ;; info address stdout ;; info symbol &stdout ;; print stderr ;; list stdout ;; info variables std".split(" ;; ")
    yield from [*asked[:-1], "break leaf", "run", *asked[:-1], "up", "print stdout", "print sizeof(*stdout)"]


def displays():
    """Expressions that are shown at each stop, in and out of their blocks."""
    yield from ("display 1+1 ;; display/x 16 ;; display ;; break leaf ;; display n ;; info display ;; run ;; display n ;; display/x doubled ;; display/2xw $sp ;; display/s \"abc\" ;; display/s why ;; info display ;; next ;; undisplay 2 ;; disable display 3 ;; next ;; info display"
                " ;; up ;; display ;; delete display 6 ;; undisplay 99 ;; undisplay x ;; undisplay $nothing ;; enable display ;; display ;; down ;; finish ;; display nosuch ;; info display ;; tbreak down ;; display total ;; display/c total ;; display/3dw &total ;; continue"
                " ;; display depth ;; display why ;; next ;; next ;; stepi ;; finish ;; continue ;; undisplay 1-3 0 ;; info display ;; undisplay 5-4 ;; undisplay -1 ;; display/q 0 ;; display/2 5 ;; display/2d 5 ;; display *(int*)0 ;; display/4s 0 ;; display/w 0 ;; info display ;; display"
                " ;; disable display ;; continue ;; info display ;; enable display 8-10 ;; until ;; jump 9 ;; delete display ;; info display ;; display ;; display/d ;; display/ total ;; kill ;; display").split(" ;; ")


def files_of_memory():
    """Values and memory that go to files and come back, and what's found in memory. The files are compared too."""
    kinds = ("", "binary ", "ihex ", "srec ", "tekhex ", "verilog ")
    show = "shell od -An -c -N 900 m.out"
    yield "shell rm -f m.out a.out b.out c.out d.out"
    yield from ("find ;; find &matrix ;; find &matrix, +sizeof(matrix), 3 ;; print $_ ;; print $numfound ;; find/b &matrix, +sizeof(matrix), 3 ;; find/w1 &matrix, +sizeof(matrix), 3,4 ;; find/h &matrix, &matrix[1][2], 5 ;; find/g &matrix, +24, 5 ;; find &matrix, +24, 99"
                " ;; find &matrix, &matrix-1, 99 ;; find &matrix, +24 ;; find/z &matrix, +24, 1 ;; find words, +200, \"two\" ;; find/w0 &matrix, +24, 3 ;; find &matrix, +2, 3 ;; find &matrix, +0xffffffffffffffff, 3 ;; find &matrix, +24, 3 4 ;; find &matrix, +24, 3, ;; find &matrix, +24, \"x\""
                " ;; find/b &matrix, +24, 300 ;; print $_ ;; compare-sections ;; compare-sections .text ;; compare-sections .nosuch ;; compare-sections -r ;; restore m.out ;; dump ;; dump value ;; dump value m.out ;; dump memory ;; dump memory m.out ;; dump memory m.out 1 ;; dump memory m.out 5 1"
                " ;; dump memory m.out 1 5 ;; dump value /nonexistent/x counter ;; dump value m.out nosuch ;; break main ;; run").split(" ;; ")
    for kind in kinds:
        for what in ("value m.out matrix", "value m.out words", "value m.out 5", "memory m.out main main+70", "memory m.out 0x401ffe 0x402035", "memory m.out $sp $sp+20", "memory m.out 0x400000 0x400900", "value m.out counter"):
            yield from [f"dump {kind}{what}", show]
    for how in ("append value m.out counter", "append memory m.out &matrix &matrix[1]", "append binary value m.out matrix[1]"):
        yield from [how, show]
    yield from ("find words[0], +50, \"two\" ;; find words[0], +50, 't', 'w' ;; find words[0], +50, (char)'t', (char)'w' ;; find $sp, +100000000, 77 ;; find 0x10, +5, 1 ;; find &matrix, +0, 1 ;; find/2 &matrix, +24, (char)0 ;; print $_ ;; print $numfound ;; find/b3 &matrix, +24, 0"
                " ;; find &matrix, +24, (short)3 ;; find &matrix, +24, 1.5 ;; find &matrix, +24, matrix[0] ;; find 1+, 3 ;; find &matrix, 24, 1 ;; restore ;; dump value a.out matrix ;; restore a.out binary &matrix ;; restore a.out binary &matrix 4 8 ;; print matrix ;; restore a.out binary &matrix 4"
                " ;; restore a.out binary &matrix 40 ;; restore a.out binary &matrix 8 4 ;; restore a.out binary &matrix -1 ;; dump ihex value b.out matrix ;; set var matrix[1][1]=77 ;; restore b.out ;; print matrix ;; dump srec value c.out matrix ;; set var matrix[1][1]=78 ;; restore c.out"
                " ;; print matrix ;; restore b.out 4 ;; print matrix ;; restore b.out 0 0x404034 0x404038 ;; restore b.out 0 0x5 ;; print matrix ;; restore nosuch binary 0 ;; restore nosuch ;; restore a.out ;; dump srec memory c.out main main+70 ;; restore c.out 0 ;; restore a.out foo"
                " ;; dump ihex memory d.out 0x404000 0x404100 ;; restore d.out ;; compare-sections ;; compare-sections .data").split(" ;; ")
    # Memory is searched in pieces, and what's looked for may lie in two of them. What's found may lie in what was found before
    yield from ("set $from = $sp - 70000 ;; set var *(int *)($from + 15997) = 0x5a17c3e1 ;; set var *(int *)($from + 31998) = 0x5a17c3e1 ;; set var *(int *)($from + 47999) = 0x5a17c3e1 ;; find $from, +70000, 0x5a17c3e1 ;; print $_ - $from"
                " ;; find/b $from, +70000, (char)0xe1, (char)0xc3, (char)0x17 ;; print $numfound ;; find/b &matrix, +24, (char)0, (char)0 ;; print $numfound").split(" ;; ")
    # The heap goes over a border of 64 KB, where lines of ihex end
    yield from ("print ((void *(*)(long))malloc)(1)", "set var *(int *)0x40fffe = 0x11223344")
    for kind in kinds:
        for what in ("0x40fff9 0x410016", "0x40fff0 0x410010", "0x40ffff 0x410001"):
            yield from [f"dump {kind}memory m.out {what}", show]


def regions():
    """What the user says of memory, and what can't be read then."""
    yield from ("mem ;; info mem ;; mem 0x404000 0x405000 ro ;; mem 0x401000 0x402000 rw 32 cache ;; mem 0x500000 0x600000 wo 8 verify hwbreak ;; mem 0x500000 0x600000 wo 8 hwbreak ;; mem 0x900000 0 ;; info mem ;; mem 0x10 0x5 ;; mem 0x10 0x10 ;; mem x ;; mem 0x1000 ;; mem 1 2 flash"
                " ;; mem 3 4 64 ro cache ;; mem 1 3 16 ;; mem 0x401800 0x401900 ;; mem 0x400000 0x401001 ;; info mem ;; delete mem 7 ;; disable mem 2 ;; info mem ;; disable mem ;; info mem ;; enable mem ;; enable mem 99 ;; delete mem x ;; delete mem ;; info mem ;; mem auto ;; info mem"
                " ;; break main ;; run ;; mem 0x404000 0x405000 ro ;; print matrix ;; set var matrix[0][0]=5 ;; print matrix ;; x/4xb 0x402000 ;; x/2xw 0x403ff8 ;; info registers rip ;; set mem inaccessible-by-default off ;; x/4xb 0x402000 ;; set var matrix[0][0]=5 ;; mem auto ;; x/4xb 0x402000"
                " ;; set mem inaccessible-by-default on ;; delete mem ;; mem 0x404000 0x405000 wo ;; print matrix ;; info mem ;; mem auto ;; print matrix").split(" ;; ")


def texts():
    """Texts and lists that have to go into the program's memory first."""
    yield from ("print *\"abc\" ;; print \"abc\"+1 ;; print &\"abc\" ;; print {1,2} ;; whatis {1,2} ;; print {1,2}[1] ;; print sizeof({1,2,3}) ;; print {'a','b'} ;; print {1.5,2} ;; print {1,2l} ;; print {1} ;; print {} ;; print {\"a\",\"b\"} ;; print {{1,2},{3,4}}"
                " ;; set $a={1,2,3} ;; print $a ;; print {counter} ;; break main ;; run ;; print *\"abc\" ;; print \"abc\"+1 ;; print &\"abc\" ;; print *&\"abc\" ;; x/s \"hello\" ;; print (char*)\"abc\" ;; print (long)\"abc\" ;; print \"abc\"[1] ;; print \"abc\"==1 ;; print &*\"abc\""
                " ;; print {1,2}+1 ;; print *\"abc\"@2 ;; whatis \"abc\"+1 ;; whatis &\"abc\" ;; print {int}&counter ;; print {counter,1} ;; print *{7,8} ;; print strlen(\"hello\") ;; print (int)strlen(\"hello\") ;; print ((int(*)(const char*))puts)(\"hi\") ;; print (int)puts(\"ho\")"
                " ;; print words[0]=\"new\" ;; print words[0] ;; print text ;; set var text=\"abc\" ;; print text ;; print/x {1,2} ;; print $_streq(\"a\",\"a\") ;; print matrix[0]={7,8,9} ;; print matrix ;; print {1,2}==1 ;; print (long){1,2}"
                " ;; print (int)printf(\"%d %s\\n\", 5, \"five\") ;; print (int)fflush(0) ;; call (void)puts(\"x\") ;; print {1 ;; print {1,} ;; print {int} ;; print {int,1}").split(" ;; ")


def layouts():
    """Where the members of a structure are, and where nothing is."""
    for v in "abcdefghijklmnopqrs":
        yield from (f"{how} {v}" for how in ("ptype/o", "ptype/ox", "ptype/oxd", "ptype", "whatis/o", "print sizeof"))


def red_zone():
    """A function that calls none keeps its variables below its stack pointer, and a call from the debugger mustn't touch them."""
    yield from ["break leaf", "run", "next", "info locals", "info args", "print down(3)", "info locals", "info args", "print $rsp", "print leaf(4)", "x/40xw $rsp-128", "finish"]


def files():
    """Breakpoints when the program's file or its symbols are exchanged under them."""
    calls, values = harness.build("calls"), harness.build("values")
    yield from ("break leaf ;; break *0x401181 ;; break calls.c:9 ;; break 30 ;; tbreak down ;; symbol-file ;; info breakpoints ;; break leaf ;; list ;; print leaf ;; info symbol leaf ;; symbol-file CALLS ;; info breakpoints ;; run ;; bt ;; kill"
                " ;; enable ;; file VALUES ;; info breakpoints ;; list 3,4 ;; file CALLS ;; info breakpoints ;; enable ;; run ;; kill ;; file ;; info breakpoints ;; break leaf ;; list ;; set breakpoint pending on ;; break down ;; info breakpoints"
                " ;; file CALLS ;; info breakpoints ;; run ;; bt").replace("CALLS", str(calls)).replace("VALUES", str(values)).split(" ;; ")


def broken_calls():
    """Calls of functions that end in a signal, at a breakpoint, or with the program."""
    yield from ("break main ;; run ;; print follow(0) ;; bt ;; info frame ;; up ;; info frame ;; up ;; info frame ;; info breakpoints ;; set unwind-on-signal on ;; print follow(0) ;; bt ;; set unwind-on-signal off ;; print follow(0) ;; bt ;; break follow ;; print follow(0) ;; bt ;; print $rsp"
                " ;; x/8xg $rsp ;; finish ;; delete ;; print send(10) ;; bt ;; print seen ;; signal 0 ;; bt ;; run ;; print send(9) ;; bt ;; print exit(3) ;; run ;; print ((void(*)(int))exit)(3) ;; bt").split(" ;; ")


def lists(program):
    """All names of a program by kind, and where each function's variables are."""
    def talk():
        out = subprocess.run(["readelf", "-sW", harness.build(program)], capture_output=True, text=True, check=True).stdout
        functions = sorted({m[1] for m in re.finditer(r" FUNC +\w+ +\w+ +\d+ ([A-Za-z]\w*)$", out, re.M)})
        for kind in ("functions", "variables", "types"):
            yield from [f"info {kind}", f"info {kind} -q", f"info {kind} s", f"info {kind} ^[a-m]", f"info {kind} nosuch", f"info {kind} -q nosuch", f"info {kind} -n", f"info {kind} -t int", f"info {kind} -t 'int (int)' a", f"info {kind} [", f"info {kind} -t"]
        yield from ["info scope", "info scope nosuch", "info address", "info address nosuch", "info address main", "info address _start", "info address int"]
        yield from (f"info scope {f}" for f in functions if program != "calls-symbols" and not f.startswith("_") and f not in ("both", "helper", "in_a_header", *(["nested"] if "clang" in program else [])))      # these are in several places, and gdb takes any
        yield from (f"info scope {n}" for n in range(5, 50, 3))
        yield from ["break main", "run", "info scope main", "info address main", "info address argc", "info address argv", "next", "next", "next", "info scope *$pc"]
    return talk


def disassembled(program):
    """The code of each function in every way, and the line of each instruction that's stepped over."""
    def talk():
        out = subprocess.run(["readelf", "-sW", harness.build(program)], capture_output=True, text=True, check=True).stdout
        # A name that several files have, or a part of a function, gdb finds in its own order
        names = [m[1] for m in re.finditer(r" FUNC +\w+ +\w+ +\d+ ([A-Za-z_]\w*)$", out, re.M)]
        for f in sorted(n for n in set(names) if names.count(n) == 1):
            yield from (f"disassemble {how}{f}" for how in ("", "/r ", "/b ", "/m ", "/s ", "/rs "))
        yield from ["set disassembly-flavor intel", *(f"disassemble /s {f}" for f in sorted(set(names) & {"main", "again", "_start", "last"})), "set disassembly-flavor att", "break main", "run", "disassemble", "disassemble /s", "set disassemble-next-line on"]
        # At the end of a function without rules for the stack gdb doesn't know the caller (doc 02 §9)
        if program != "beginnings":
            yield from ["step", "stepi", "next", "stepi", "stepi", "up", "down", "finish"] * 5
    return talk


def beginnings():
    """Functions that say nothing of their stack, by single instructions up to the last one in front of the `nop` where they've set
    themselves up. From there on npkdebug sees how they end, and gdb doesn't."""
    out = subprocess.run(["objdump", "-d", "--no-show-raw-insn", harness.build("beginnings")], capture_output=True, text=True, check=True).stdout
    yield from ["break main", "run"]
    for name, body in re.findall(r"<(f\d+)>:\n(.*?)\n\n", out, re.S):
        steps = [line.split("\t")[1].strip() for line in body.splitlines()].index("nop")
        yield from [f"tbreak *{name}", "continue", "bt", "info frame", *(["stepi", "bt", "info frame", "up", "info frame", "down"] * (steps - 1))]


def instructions():
    """Every way to ask for code, with ranges that begin or end elsewhere, and what comes next."""
    yield from ("disassemble ;; disassemble main ;; disassemble /r leaf ;; disassemble /b leaf ;; disassemble /m two ;; disassemble /s two ;; disassemble /ms two ;; disassemble /rb two ;; disassemble leaf,+8 ;; disassemble leaf,main"
                " ;; disassemble /r leaf,+8 ;; disassemble /s leaf,+20 ;; disassemble /m leaf,+20 ;; disassemble 0 ;; disassemble 0x401181 ;; disassemble /x leaf ;; disassemble / ;; disassemble leaf, ;; disassemble ,leaf ;; disassemble nosuch"
                " ;; disassemble leaf+4,leaf ;; disassemble _start ;; disassemble printf ;; disassemble /rs down ;; disassemble /rm down ;; disassemble/s down ;; disassemble /r/s down ;; disassemble leaf main ;; disassemble 0x401186,0x401189"
                " ;; disassemble 0x401187 ;; disassemble 5 ;; disassemble 0,4 ;; disassemble main+1000 ;; disassemble sum ;; disassemble \"x\" ;; disassemble total ;; disassemble &total,+4 ;; x/3i leaf ;; x/-3i leaf+20 ;; x/2i ;; x/-2i main"
                " ;; break leaf ;; run ;; disassemble ;; up ;; disassemble $pc,+12 ;; disassemble /s $pc,+12 ;; x/2i $pc ;; x/i ;; x/-2i $pc ;; x/3i leaf ;; x/-3i ;; print $_ ;; print $__ ;; x/i $rip ;; display/2i $pc ;; info display ;; x/0i $pc"
                " ;; x/i 0 ;; x/2xb $pc ;; x ;; x/i $pc ;; x ;; set disassembly-flavor intel ;; x/3i $pc ;; disassemble down ;; set disassembly-flavor att ;; set print symbol off ;; x/3i $pc ;; set print symbol on"
                " ;; set print max-symbolic-offset 3 ;; x/5i $pc ;; disassemble leaf,+10 ;; set print max-symbolic-offset unlimited ;; set disassemble-next-line on ;; next ;; stepi ;; stepi ;; nexti ;; finish ;; set disassemble-next-line auto"
                " ;; stepi ;; info line ;; x/i ;; info line leaf ;; x/i ;; x/3iw leaf ;; x/3ib leaf ;; output/i $pc ;; print/i 5 ;; set print asm-demangle on ;; stepi ;; set disassemble-next-line on ;; frame 0 ;; break printf ;; next ;; delete 1"
                " ;; continue ;; stepi ;; bt ;; set print address off ;; stepi ;; frame function main ;; set print address on ;; set disassembly-flavor intel ;; finish ;; set disassemble-next-line auto ;; stepi ;; nexti ;; frame function main"
                " ;; info line 9 ;; x ;; x/i ;; x/2i ;; x/3xb ;; info line 33 ;; info line ;; x ;; info line 5 ;; info line 8 ;; info line 9 ;; info line 13 ;; info line 14 ;; info line 36 ;; info line 37 ;; info line 38 ;; info line 39").split(" ;; ")


def handlers():
    """Steps into the handler of a signal, out of it, and over it; and a signal amid a single step."""
    for way in ("next", "step", "until"):
        yield from ["break 18", "run", "delete", *[way] * 6, "bt", *[way] * 14, "kill"]
    yield from ["handle SIGILL nostop noprint", "handle SIGUSR1 nostop noprint"]
    for way in ("finish", "next", "until", "stepi", "nexti"):
        yield from ["break inner", "run", "bt", *[way, "bt"] * 8, "delete", "advance 18", "kill"]
    # Behind a handler that says where to go on, gdb loses the step
    yield from ["break handled.c:29", "run", "stepi", "stepi", "advance outer", "info frame", "finish", "info frame", "frame", "up", "down", "info symbol $pc", "x/2i $pc", "stepi", "frame 0", "stepi", "kill"]


def by_signal():
    """The same where a handler comes back to code without lines, and steps through the stubs of functions."""
    yield from ["break send", "run", "info breakpoints", "delete", "stepi", "stepi", "step", "stepi", "next", "stepi", "bt", "step", "bt", "finish", "stepi", "stepi", "stepi", "bt", "step", "step", "bt", "step", "info program", "kill"]
    yield from ["handle SIGUSR1 nostop", "handle SIGUSR2 nostop noprint", "break 14", "run", *["next"] * 3, "info program", "kill", "run", *["step"] * 9, "bt", "kill", "delete"]
    yield from ["handle SIGUSR1 stop print", "run", "break *$pc", "continue", "continue", "delete", "run", "signal 0", "run", "signal SIGUSR1", "run", "nexti", "nexti", "until", "until", "advance send"]


def tails():
    """Steps through stubs at the end of functions, and values that parameters had at the entry."""
    for way in ("step", "next", "until"):
        yield from ["break says", "run", "delete", *[way] * (4 if way == "next" else 15), "kill"]
    for way in ("step", "next", "finish"):
        yield from ["break long_", "run", "delete", "stepi 3", way, "bt", "kill"]
    yield from ("break goes ;; run ;; print n@entry ;; print n@entry + 1 ;; print &n@entry ;; whatis n@entry ;; ptype n@entry ;; print sizeof(n@entry) ;; print n@ entry ;; print n @entry ;; print n@entry2 ;; print n@entr ;; print sink@entry"
                " ;; print nosuch@entry ;; print main@entry ;; print n@entry@2 ;; print n@entry = 3 ;; print sink@1 ;; display n@entry ;; info display ;; step ;; output n@entry ;; print (long)n@entry ;; print/x n@entry ;; up ;; print argc@entry"
                " ;; print n@entry ;; info scope goes").split(" ;; ")
    for way in ("no", "only", "preferred", "if-needed", "both", "compact", "default"):
        yield from [f"set print entry-values {way}", "bt", "frame 0", "info frame", "info args"]


def doubles():
    yield from ("break helper ;; break both ;; info breakpoints ;; print helper ;; print both ;; info line both ;; info scope helper ;; list both ;; print listen ;; run ;; print listen ;; info symbol listen ;; break listen ;; info line listen ;; bt ;; print &helper ;; break *helper ;; tbreak both ;; info symbol both ;; clear helper"
                " ;; info breakpoints ;; continue ;; continue ;; continue ;; continue ;; until helper ;; advance both ;; x/2i both").split(" ;; ")


def moved():
    """Breakpoints by address in a program that lies elsewhere once it runs."""
    yield from ("break *main+4 ;; break *leaf ;; break *&down ;; info breakpoints ;; run ;; info breakpoints ;; continue ;; bt ;; kill ;; run ;; info breakpoints ;; break *0x555555555189 ;; info breakpoints ;; delete 1 ;; kill ;; run ;; continue"
                " ;; info breakpoints ;; clear *leaf ;; info breakpoints").split(" ;; ")


def no_memory():
    """Breakpoints where there's no memory: the program isn't let run past them."""
    yield from ("break *5 ;; info breakpoints ;; run ;; next ;; info breakpoints ;; delete ;; break leaf ;; run ;; break *5 ;; break *6 ;; info breakpoints ;; continue ;; bt ;; info program ;; stepi ;; next ;; step ;; finish ;; tbreak *7 ;; until"
                " ;; advance down ;; print leaf(3) ;; disable 2 ;; continue ;; disable ;; enable 2 ;; continue ;; enable 1 ;; enable 2 ;; disable 1 ;; condition 2 1 == 0 ;; continue ;; info breakpoints ;; kill ;; starti ;; continue ;; stepi"
                " ;; info program ;; delete ;; dprintf *9,\"x\" ;; continue ;; delete").split(" ;; ")
    # An address in a library, which isn't there yet when the program starts again
    out = subprocess.run(["gdb", "-q", "-nx", "-batch", "-iex", "set debug-file-directory /nonexistent", "-ex", "break main", "-ex", "run", "-ex", "print (long)puts", harness.build("calls")], capture_output=True, text=True, check=True).stdout
    at = re.search(r"\$1 = (\d+)", out)[1]
    yield from ("break leaf", "run", f"break *{at}", "info breakpoints", "continue", "run", "info breakpoints", "continue", "kill", "starti", "info breakpoints", "continue")


@once
def older_and_newer():
    folder = own_folder() / "newer"
    folder.mkdir()
    made = harness.build("calls").stat().st_mtime
    for name, later in (("calls.c", 10), ("parts.c", -10)):
        (folder / name).write_bytes((harness.SOURCES / name).read_bytes())
        os.utime(folder / name, (made + later, made + later))
    return folder


def newer():
    """A source that has changed since the program was made. That's said once, when it's read."""
    folder = older_and_newer()
    yield from [f"set substitute-path {harness.SOURCES} {folder}", "info line 5", "info source", "break leaf", "list 1", "list", "run", "frame", "next", "directory", "list 1", "list", "bt", "kill", f"file {harness.build('parts')}", "list main", "list"]


def tables_of_lines(name):
    """What a compiler says of the lines, row by row: with several ways through one line, and with lines that have no code."""
    return lambda: ["list main", "info scope main", f"maintenance info line-table {name}"]


def questions(name):
    """The lines of tests/questions/NAME.txt, one after the other. Each part begins without breakpoints and without a program that runs."""
    def talk():
        for part in (harness.ROOT / "tests/questions" / f"{name}.txt").read_text().split("---\n"):
            yield from part.strip().split("\n")
            yield from ["kill", "delete", "set can-use-hw-watchpoints 1", "set disassemble-next-line off"]
    return talk


made = harness.build                                      # tests/suite.py has another one for the program that a talk is about


# The dynamic linker may have instructions that gdb can't record. So it finds all functions before the program begins
AT_ONCE = "set environment LD_BIND_NOW 1"


def alone(name, program, file, *first):
    """The parts of tests/questions/FILE.txt, each in a run of its own: what they leave behind isn't easily put away. `first` comes before each."""
    def other(m):
        """A program that's named in the talk has to be there."""
        return str(made(m[1]) if m[1] in harness.PROGRAMS else harness.BUILT / m[1])

    def talk(part):
        return lambda: [*first, *re.sub(r"PROGRAMS/([\w.+-]+)", other, part.strip()).split("\n")]
    parts = (harness.ROOT / "tests/questions" / f"{file}.txt").read_text().split("---\n")
    return {f"{name} {i + 1}": (program, talk(p)) for i, p in enumerate(parts)}


def script(name):
    """The parts of tests/scripts/NAME.gdb, each read from a file of its own, so that an error ends only one of them."""
    @once
    def files():
        folder = own_folder() / "scripts" / name
        folder.mkdir(parents=True)
        (folder / "hello.gdb").write_text("echo hello\\n\nprint 1\n")
        parts = (harness.ROOT / "tests/scripts" / f"{name}.gdb").read_text().split("---\n")
        for i, part in enumerate(parts):
            (folder / f"{i}.gdb").write_text(part)
        return folder, len(parts)

    def talk():
        folder, count = files()
        yield f"cd {folder}"
        # Questions are asked, and nobody is there to answer
        yield "set confirm on"
        for i in range(count):
            yield f"source {i}.gdb"
    return talk


def stubs():
    """Functions of a library before it's there, when only the program's own stub is known, and others that a resolver chooses."""
    yield from ("print printf ;; print &printf ;; print *printf ;; print sizeof(printf) ;; ptype printf ;; whatis printf ;; print printf(\"x\") ;; print printf@plt ;; print 'printf@plt' ;; print nosuch ;; info symbol printf ;; info address printf"
                " ;; info line printf ;; info scope printf ;; list printf ;; break printf ;; tbreak printf ;; break printf if 1 == 1 ;; break *printf ;; info breakpoints ;; x/2xb printf ;; skip function printf ;; until printf ;; print fflush == printf"
                " ;; print puts ;; break puts ;; break __stack_chk_fail ;; delete ;; break printf ;; run ;; bt ;; info breakpoints ;; print printf ;; print 'printf@plt' ;; finish ;; delete ;; tbreak printf ;; continue ;; info symbol printf"
                " ;; print $_exitcode ;; kill ;; print printf ;; info breakpoints ;; complete break print").split(" ;; ")
    yield from ("complete break print ;; complete break ma ;; complete break __stack ;; complete print fflu ;; complete list prin ;; complete x/x prin ;; list _start ;; list ;; ptype _start ;; whatis _start ;; whatis &_start ;; ptype &_start"
                " ;; ptype *_start ;; whatis *_start ;; list leaf ;; list _start ;; list ;; ptype &printf ;; ptype 'printf@plt' ;; ptype stdout ;; ptype _init ;; whatis _edata ;; ptype _edata ;; ptype &_edata ;; print _edata ;; print &_edata"
                " ;; print sizeof(_edata)").split(" ;; ")
    yield from ("break main ;; run ;; print strlen ;; print &strlen ;; whatis strlen ;; whatis &strlen ;; ptype strlen ;; ptype &strlen ;; ptype *strlen ;; print sizeof strlen ;; print strlen + 1 ;; print (long)strlen ;; print/x strlen"
                " ;; output strlen ;; print strlen == 0 ;; x/1xb strlen ;; info symbol strlen ;; info address strlen ;; break strlen ;; info breakpoints ;; print $strlen = strlen ;; info line strlen ;; info scope strlen ;; list strlen"
                " ;; ptype strlen(\"a\") ;; print &strlen == &strlen ;; print malloc ;; print *malloc ;; print malloc + 1 ;; print malloc == 0 ;; print !malloc ;; print -malloc ;; print malloc[1] ;; print stdout ;; print environ ;; print &environ"
                " ;; print (long)&environ").split(" ;; ")
    yield from ("info functions ^mtx ;; info functions ^mq_o ;; info functions ^pthread_mutex_l ;; info variables ^_dl_r").split(" ;; ")


def chosen():
    """Breakpoints at functions that are chosen when the program starts."""
    yield from ("print plus ;; break plus ;; break strlen ;; info breakpoints ;; run ;; bt ;; info breakpoints ;; continue ;; continue ;; bt ;; info breakpoints ;; continue ;; info breakpoints ;; print plus ;; print plus(1,2) ;; break plus"
                " ;; print strlen ;; print $x = malloc ;; whatis $x ;; print $y = strlen ;; run ;; print (int)plus(2,3) ;; print $f = by_adding ;; print $g = &by_adding ;; print $x(3)").split(" ;; ")


def spaces():
    """Libraries in several lists of the dynamic linker."""
    yield from ("info sharedlibrary ;; info linker-namespaces ;; print $_linker_namespace_count ;; break look ;; run ;; info sharedlibrary ;; info linker-namespaces ;; continue ;; info sharedlibrary ;; info linker-namespaces"
                " ;; print $_linker_namespace ;; print $_linker_namespace_count ;; continue ;; info linker-namespaces ;; info linker-namespaces 1 ;; info linker-namespaces 5 ;; info linker-namespaces [[2]] ;; info linker-namespaces x"
                " ;; info linker-namespaces 1 2 ;; info sharedlibrary counter ;; info sharedlibrary zz ;; break count ;; info breakpoints ;; continue ;; bt ;; print $_linker_namespace ;; print $_linker_namespace_count ;; print counted"
                " ;; print &counted ;; frame 1 ;; print $_linker_namespace ;; delete 2 ;; continue ;; info linker-namespaces ;; continue ;; info linker-namespaces ;; continue ;; info linker-namespaces ;; info sharedlibrary").split(" ;; ")
    yield "run"
    yield from ("info sharedlibrary ;; continue ;; info sharedlibrary ;; info linker-namespaces ;; continue ;; info sharedlibrary ;; info linker-namespaces 2 ;; break count ;; continue ;; print $_linker_namespace ;; next ;; next ;; print $_linker_namespace ;; step ;; info symbol $pc ;; finish ;; delete 2 ;; continue ;; info sharedlibrary ;; continue ;; info sharedlibrary ;; continue ;; info sharedlibrary ;; print _dl_debug_state ;; info symbol _dl_debug_state").split(" ;; ")


def probes():
    """Probes, and libraries whose symbols nobody wants."""
    yield from ("info probes ;; enable probes ;; break main ;; run ;; info probes ;; info probes stap rtld ;; info probes all rtld init ;; info probes stap . . ld-linux ;; info probes stap . . nosuch ;; info probes dtrace ;; info probes nosuch"
                " ;; info probes stap [ ;; info probes stap a [ ;; info probes stap a b [ ;; disable probes rtld map_start ;; enable probes rtld ;; disable probes nosuch ;; break -probe-stap rtld:init_start ;; break -probe rtld:map_start"
                " ;; break -probe-stap libc:cond_wait ;; break -probe nosuch ;; break -probe-stap libc.so.6:libc:setjmp ;; break -probe-dtrace rtld:init_start ;; break -probe ;; tbreak -probe-stap setjmp ;; info breakpoints ;; nosharedlibrary"
                " ;; info sharedlibrary ;; sharedlibrary ld ;; info sharedlibrary ;; sharedlibrary [ ;; sharedlibrary ;; info sharedlibrary ;; print puts ;; nosharedlibrary ;; print puts ;; print printf ;; bt").split(" ;; ")


def patterns():
    """A breakpoint in every function that fits a pattern."""
    yield from ("rbreak ^t.o$ ;; rbreak ^t.o$  ;; info breakpoints ;; delete ;; rbreak calls.c:^d ;; rbreak nosuch ;; rbreak [ ;; rbreak calls.c: ;; rbreak nosuch.c:leaf ;; rbreak nosuch.c: ;; rbreak calls.c : ^d ;; rbreak calls.c:nosuch"
                " ;; rbreak ^main ;; rbreak lea ;; rbreak ^_start$ ;; info breakpoints ;; delete ;; rbreak ;; run ;; info breakpoints").split(" ;; ")


def logging():
    """What's said goes into a file."""
    yield "shell rm -f q1 q2"
    yield from ("set logging file q1 ;; set logging enabled on ;; set logging overwrite on ;; set logging redirect on ;; set logging debugredirect on ;; set logging file q2 ;; set logging enabled off ;; shell cat q1 ;; set logging enabled on"
                " ;; print 1 ;; nosuch ;; set logging enabled off ;; shell cat q2 ;; set logging on ;; echo hi\\n ;; set logging off ;; shell cat q2 ;; with logging enabled on -- print 5 ;; show logging enabled ;; shell cat q2 ;; set logging xx"
                " ;; set logging enabled maybe ;; set logging overwrite ;; set logging file ;; set logging file a b ;; show logging file").split(" ;; ")


def odd_signs():
    """What no expression has, what can't be compared, and what $_ is."""
    yield from ("print $z < 3 ;; print $z == 3 ;; print $z != 3 ;; print $z >= 3 ;; print 3 > $z ;; print $z < $z ;; print $z == $z ;; print 1.5 < &total ;; print &total < 1.5 ;; print &total == 1.5 ;; print leaf < 1.5 ;; print 1 ; 2 ;; print 1;"
                " ;; print ; ;; print 1 ` 2 ;; print nosuch # 2 ;; print nosuch + # ;; print total # ;; print total \\ ;; print total \\ 2 ;; print \\x ;; print 1 ? ;; print 1 @ 2 ` 3 ;; print 1 $ ;; print 1 } ;; print 1 ] ;; print 1 \"x\""
                " ;; print sizeof \\ ;; print (int) \\ ;; print -\\ ;; info breakpoints ;; break leaf ;; break two ;; info breakpoints ;; print $_ ;; info breakpoints 1 ;; print $_ ;; whatis $_ ;; output total ;; info line leaf ;; print $_"
                " ;; info symbol leaf ;; print $_ ;; info address leaf ;; print $_ ;; info breakpoints 9 ;; print $_ ;; print $_ ;; print $__ ;; list leaf ;; print $_ ;; info scope leaf ;; print $_").split(" ;; ")


TALKS = {
    **{f"script {n}": ("resting" if n == "threads" else "calls", script(n)) for n in ("own", "loops", "hooks", "stops", "pipes", "frames", "threads")},
    "stubs": ("calls", stubs), "chosen": ("chosen", chosen), "spaces": ("spaces", spaces), "probes": ("calls", probes), "patterns": ("calls", patterns), "logging": ("calls", logging), "newer": ("calls", newer), **{f"tables of lines {p}": (p, tables_of_lines(f)) for p, f in (("scopes-fast", "scopes.c"), ("objects-fast", "objects.cc"), ("values-clang", "values.c"), ("pieces-clang", "pieces.c"), ("tails", "tails.c"))}, "odd signs": ("calls", odd_signs),
    **{f"lists {p}": (p, lists(p)) for p in ("calls", "values", "values-clang", "kinds", "scopes", "scopes-fast", "scopes-clang", "fast", "pieces", "pieces-clang", "parts", "folded-2", "folded-clang", "threads", "values-dwarf4", "values-dwarf3", "calls-symbols", "registers", "computed")},
    "instructions": ("calls", instructions), **{f"disassembled {p}": (p, disassembled(p)) for p in ("calls", "values-clang", "fast", "folded-2", "folded-clang", "pieces", "pieces-clang", "scopes-fast", "parts", "bare", "beginnings")},
    **{f"watching {p}": (p, questions(f"watching-{p}")) for p in ("watched", "pointed", "calls", "fast", "folded-2", "values", "signals")},
    **{name: row for p in ("family", "forks", "lends", "calls", "watched", "reads") for name, row in alone(f"programs {p}", p, f"programs-{p}").items()},
    **{f"casts {part}": ("casts", questions(f"casts-{part}")) for part in ("table", "arrays", "lists", "operators")}, "placeless": ("placeless", questions("placeless-values")),
    **alone("numbers", "scopes", "numbers"), "displays scopes": ("scopes", questions("displays")), **alone("stopped", "scopes", "stopped"),
    **alone("lent", "lending", "lent"), **alone("enums", "kinds", "enums"), **alone("nothing", "values", "nothing"), **alone("nothing objects", "objects", "nothing-objects"), **alone("printf", "values", "printf"), **alone("onwards", "values", "onwards"), **alone("virtually", "virtually", "virtually"), **alone("typeless", "calls-symbols", "typeless"), "assembled": ("assembled", questions("assembled")), "assembled cpp": ("assembled-cpp", questions("assembled-cpp")), "signals": ("signals", questions("signals")), **alone("arriving", "rounds", "arriving"), "system calls": ("watched", questions("system-calls")),
    **alone("tape", "calls", "tape", AT_ONCE), **alone("tape asked", "calls", "tape-asked", AT_ONCE), **alone("tape back", "backs", "back", AT_ONCE), **alone("tape signals", "signals", "back-signals", AT_ONCE), **alone("tape library", "twins", "back-library"), **alone("tape sudden", "sudden", "back-sudden", AT_ONCE), **alone("tape stops", "calls", "back-stops", AT_ONCE), **alone("tape arriving", "rounds", "back-arriving", AT_ONCE),
    # C++
    **{f"objects {w}": ("objects", questions(f"objects-{w}")) for w in ("calls", "casts", "real", "names", "demangled", "completion")}, "completion": ("values", questions("completion")), "languages": ("objects", questions("languages")),
    **{p: (p, questions(p.split("-")[0])) for p in ("shapes", "shapes-types", "members", "tables", "tables-clang", "thrown", "given", "overloads", "references-fast")},
    "library types": ("library", questions("library-types")), **{f"{p} walk": (p, questions("library-walk")) for p in ("library", "library-fast")},
    **{f"objects-clang {w}": ("objects-clang", questions(f"objects-{w}")) for w in ("calls", "casts", "real", "names")},
    **alone("letters", "values", "letters"), **alone("large", "large", "large"), "left out": ("left-out", questions("left-out")), "sizes": ("sizes", questions("sizes")), **alone("offsets", "calls", "offsets"), **alone("surroundings", "calls", "surroundings"),
    **{f"views {w}": ("containers", questions(f"views-{w}")) for w in ("values", "settings", "methods", "types", "arguments", "damaged", "names")}, "views inside": ("wrapped", questions("views-inside")),
    "LLVM's library": ("containers-libcxx", questions("llvm-library")),
    "parted-many": ("parted-many", questions("many")),
    **{p: (p, questions("renamed")) for p in ("renamed", "renamed-fast", "renamed-clang")},
    **{p: (p, questions("framed")) for p in ("framed", "framed-4", "framed-2", "framed-blind", "framed-less", "framed-O0", "framed-clang")},
    "rooms": ("rooms", questions("rooms")), "oddities": ("oddities", questions("oddities")),
    **{p: (p, questions("definitions")) for p in ("definitions", "definitions-4", "definitions-old", "definitions-split", "definitions-clang")},
    "tongues": ("tongues", questions("tongues")),
    **{p: (p, questions("parted")) for p in ("parted", "parted-fast", "parted-4", "parted-types", "parted-types5", "parted-packed", "parted-packed4", "parted-shared", "parted-alone")},
    **{p: (p, questions(p)) for p in ("constness", "named", "explored", "explored-too")},
    **{p: (p, questions("arguments")) for p in ("arguments", "arguments-clang")},
    **alone("mixed", "mixed", "mixed"), "unreadable": ("unreadable", questions("unreadable")), "coloured": ("coloured", questions("colours")), **alone("styles", "calls", "styles"), **alone("interpreter", "calls", "interpreter"),
    "coloured in C++": ("coloured-cpp", lambda: ["set listsize unlimited", "list tokens.cc:1,400"]),
    **alone("settings values", "values", "settings-values"), **alone("settings calls", "calls", "settings-calls"), **alone("settings boxes", "boxes", "settings-boxes"),
    **alone("settings objects", "objects", "settings-objects"), **alone("settings containers", "containers", "settings-containers"), **alone("settings parts", "parts", "settings-parts"),
    # Rust
    **{f"rusty {w}": ("rusty", questions(f"rust-{w}")) for w in ("values", "expressions", "more", "functions")},
    **{f"step {p}": (p, by_lines("rusty::main", n, "step")) for p, n in (("rusty", 110), ("rusty-fast", 100))}, "next rusty-v0": ("rusty-v0", by_lines("rusty::borrowed", 30, "next", "step", "next")),
    "insns rusty": ("rusty", by_instructions("rusty::borrowed", 150, only_stack=True)), "insns rusty-fast": ("rusty-fast", by_instructions("rusty::main", 150, only_stack=True)),
    "finish rusty": ("rusty", by_lines("rusty::Area::twice", 12, "step", "finish", "up")),
    "handlers": ("handled", handlers), "by signal": ("signals", by_signal), "no memory": ("calls", no_memory), "moved": ("calls-pie", moved), "tails": ("tails", tails), "doubles": ("doubles", doubles),
    "files": ("calls", files), "broken calls": ("signals", broken_calls),
    "names parts": ("parts", names), "libraries": ("loads", libraries), "red zone": ("calls", red_zone), "layouts": ("layouts", layouts), "texts": ("values", texts), "regions": ("values", regions), "files of memory": ("values", files_of_memory), "displays": ("calls", displays), "elsewhere": ("calls", elsewhere), "next folded": ("folded", by_lines("again", 14, "next")), "next folded-2": ("folded-2", by_lines("again", 14, "next")),
    "insns beginnings": ("beginnings", beginnings),
    **{f"folded {p}": (p, folded) for p in ("folded", "folded-1", "folded-2", "folded-clang")}, "registers": ("registers", registers),
    **{f"insns {p}": (p, by_instructions("*main", 150, "info args", "info frame")) for p in ("folded-1", "folded-2", "folded-clang")}, **{f"step {p}": (p, by_lines("main", 40, "step")) for p in ("folded", "folded-1", "folded-2", "folded-clang")},
    **{f"addresses {p}": (p, addresses(p)) for p in ("folded-2", "folded-clang")},
    "scopes": ("scopes", scopes), "insns calls": ("calls", by_instructions("*main", 260, "info args")), "insns fast": ("fast", by_instructions("*main", 60, "info args", "info frame")),
    "insns pieces": ("pieces", by_instructions("*main", 120)), "insns scopes": ("scopes", by_instructions("*main", 130, "info frame")), "insns scopes-fast": ("scopes-fast", by_instructions("*main", 60, "info args")),
    "insns scopes-clang": ("scopes-clang", by_instructions("*main", 60, "info args")), "insns pieces-clang": ("pieces-clang", by_instructions("*main", 120)), "insns values-clang": ("values-clang", by_instructions("*main", 100, only_stack=True)),
    **{f"addresses {p}": (p, addresses(p)) for p in ("calls", "fast", "pieces", "pieces-clang", "scopes-fast", "scopes-clang")},
    "insns nested": ("bare", by_instructions("*_start", 30)),
    "step calls": ("calls", by_lines("main", 60, "step")), "next calls": ("calls", by_lines("main", 22, "next")), "step scopes": ("scopes", by_lines("main", 60, "step")), "until calls": ("calls", by_lines("main", 14, "until")),
    "step scopes-fast": ("scopes-fast", by_lines("main", 25, "step")), "next pieces": ("pieces", by_lines("main", 14, "next")), "step pieces": ("pieces", by_lines("main", 30, "step")), "step pieces-clang": ("pieces-clang", by_lines("main", 30, "step")),
    "mixed calls": ("calls", by_lines("leaf", 40, "step", "next", "finish", "nexti", "stepi 3", "up", "finish", "step 2", "until", "advance down")),
    "step fast": ("fast", by_lines("main", 20, "step")), "finish fast": ("fast", by_lines("last", 6, "finish")),
    "kinds": ("kinds", kinds), "looks": ("kinds", looks), "values": ("values", values), "memory": ("values", memory), "nothing much": ("values", nothing_much), "expressions": ("values", expressions), "words": ("calls", words),
    **{f"places {program}": (program, places(last)) for program, last in {"calls": 45, "values": 60, "fast": 30, "pieces": 45, "pieces-clang": 45, "values-clang": 60, "threads": 40,
                                                                         "signals": 30, "kinds": 60, "parts": 40, "values-dwarf4": 60}.items()},
}
SETUP = ["set width 0", "set height 0", "set confirm off", "set environment LINES 24", "set environment COLUMNS 80", "disable pretty-printer"]

# Where npkdebug says something else, and why
TWICE_0X = (r"print (\(int\))?(cell|\(5\+0\)|\(1==1\)|\(\(short\)seven\))\(\)", "a number that's called: gdb writes 0x0x5 for its address")
ALLOWED = [
    (r"ptype/o struct outer", "gdb adds room to a union inside of a structure, by where that stands"),
    (r"dump", "the texts of the help are our own"),
    (r"print strlen\(\"hello\"\)", "gdb names an address there, and spells it wrong"),
    (r"maint set worker-threads 4", "npkdebug takes as many as it needs"),
    (r"(output|print)/a (\*all\.f|sum|main|nothing|\$)", "a function's address is an answer"),
    (r"(output|print)/[cz] (main|f\d|\$)", "gdb begins to answer, and then finds that it can't"),
    (r"(output|print)(/x)? -a_half", "gdb loses the sign of _Float16"),
    (r"output(/s)? (\*&)?bytes", "gdb leaves out the character in front of an incomplete one"),
    # Of the talks about casts
    (r"print &?\((int|short|char|long|double|struct point) ?\[\d\]\)(arr|text|reals|grid|\$a|\(\*p@2\))|print arr = (arr|text|grid\[0\])|print \(double \[2\]\)\"\w+\"", "gdb takes the bytes of an array's address for those of the array"),
    (r"(print|whatis) (sizeof\()?\((int|short|char) ?\[\]\)[{\"].*", "gdb can't make an array as long as its list"),
    (r"print \(((int|long|float|long double|double|char|int \*)|union (mix|either))\)\{.*|print (n|pt\.x|deep\.d|mix|un|counter) ?= ?\{.*|print \*ptrs\[0\]", "gdb takes a list in braces for the address of an array, also where one number or a union is wanted"),
    (r"print \((struct (point|pair|wide)|union either|\w+ \[\d\])\)bits\.a", "gdb takes the bits around a bit field for its own"),
    (r"print \{1,2\}==\{1,2\}", "gdb compares where it has put the lists"),
    (r"print (\(struct deep\)\{pt,arr\}|\{fn\}|\{main,fn\})", "gdb says nothing of use about functions in a list, and takes the address of an array in one"),
    (r"print b \+ b", "in C that's 2"),
    (r"print \(int \[2\]\)'x'|print \(int\(int\)\)fn", "neither can be done, and gdb says something else about it"),
    (r"whatis \(_Complex float\)cd", "gdb leaves out what it's a complex number of"),
    (r"print \(char \[8\]\)ld", "gdb leaves out the character in front of an incomplete one"),
    # Of the talks about C++
    (r"set auto-load off", "it's about Python, which gdb would show these types with"),
    (r"(disable|enable|info) pretty-printer.*", "npkdebug has views of its own, and other numbers of them"),
    (r"print \(shop::(Left|Right) \*\)base", "a virtual base lies elsewhere, and gdb leaves the pointer where it was"),
    (r"explore \*0", "what an int points to is an int in gdb's Python, and a long everywhere else"),
]
# And in one talk only
ALLOWED_IN = {
    "renamed-fast": [(r"info scope sum_of", "it's in several places, and gdb takes any")],
    "oddities": [(r"print/[ac] (wave|waves\[1\])", "gdb begins with an answer and then finds that there's none (doc 02 §9)")],
    **{n: [(r"info macro (-all )?[DKE]", "gdb doesn't find what `macro define` has defined, though `print` takes it"), (r"macro expand L\(1\)", "`#x ## y` is good C")]
       for n in ("definitions", "definitions-4", "definitions-old", "definitions-split", "definitions-clang")},
    "rooms": [(r"info address number|print 'room.c'::number", "gdb takes any of the two"), (r"info sources", "gdb begins with the file that it has read last")],
    "parted-packed": [(r"info (scope|locals).*|bt full|print \*?p|print sum|print name|info args", "gdb forgets what the addresses of LLVM's split location lists count from, so it finds no variable there")],
    "parted-types5": [(r"list .*:\d+.*", "gdb takes a file for two if its units have two names for it")],
    **{f"surroundings {n}": [(r"edit \*.*", "gdb says it behind what the editor says, when it isn't at a terminal"), (r"info auto-load local-gdbinit", "npkdebug has a file of its own")] for n in range(1, 10)},
    "library types": [(r"(whatis|break) std::(vector|map)<.*", "gdb knows these only with all that the library fills in"), (r"info breakpoints", "one of them only npkdebug has found")],
    **{n: [(r"ptype va", "gdb says that a function with any parameters has none"), (r"whatis (Ch<'a'>|L<-5l?>)", "gdb knows the first only as Ch<(char)97>, and has other words for what isn't there")] for n in ("arguments", "arguments-clang")},
    "LLVM's library": [(r"ptype (flags|hashed)", "npkdebug also says a class's own name for a type where gdb doesn't find it"), (r"ptype call", "gdb writes out the class of a lambda among the parameters")],
    **{f"settings values {n}": [(r"show radix", "gdb only says it to somebody who types")] for n in (2, 3)},
    "settings objects 5": [(r"break add.*", "gdb takes two away from the number that isn't there")],
    "settings calls 4": [(r"continue", "it's about breakpoints of gdb's own")],
    "settings calls 17": [(r"(set|show) breakpoint condition-evaluation.*", "here the program can work a condition out itself")],
    "views methods": [(r"print window(\[1\]|\.size\(\))", "gdb has no method for std::span")],
    "views types": [(r"ptype (numbers|words|ages|texts|std::vector<.*)", "gdb shows only the name of a class of the library. For that there's `whatis`"),
                    (r"whatis (ages\.begin\(\)|map_it)", "gdb doesn't shorten the map's name if there's text in it")],
    "views damaged": [(r"print (text|ages|chain|numbers|no_queue|anything)", "npkdebug says that a length can't be right, and that a list comes back to itself, where gdb shows what lies there")],
    "views names": [(r"print &std::_Function_handler<.*", "gdb can't read the name that it says itself")],
    "views inside": [(r"print d", "gdb's printer for std::any fails for a pair")],
    **{f"tape {n}": [(r"print \$rax", "gdb takes back a change of memory, and leaves one of a register")] for n in (1, 2, 5)},
    "tape 6": [(r"info record", "what the debugger changes is a step of its own here, and so is a jump")],
    "tape 8": [(r"reverse-stepi|info registers rip", "what the debugger changes is a step of its own here, and so is another `$pc`")],
    "assembled": [TWICE_0X],
    "assembled cpp": [TWICE_0X, (r"print sizeof\(decltype\(nullptr\)\)", "gdb wants another name within a decltype, and has none for nullptr either")],
    "tape asked 1": [(r"info record", "nothing is thrown away here, however much it is")],
    "tape asked 2": [(r"info record|reverse-continue|print leaf\(5\)", "what a called function does isn't part of the recording here")],
    "tape asked 4": [(r"info record|reverse-continue", "what a called function does isn't part of the recording here")],
    "constness": [(r"print d\.get\(\)", "gdb takes the method for constant objects, and this one isn't"), (r"print s\.(two|S::get)\(\)", "C++ takes the one that isn't constant, and gdb the other one or none")],
    "named": [(r"(print|whatis) ?(b ?\+ ?b|b<<b|5>>b)", "in C these are numbers"), (r"print sizeof\(\*\(long\)&l\)", "gdb knows its type, and not its size")],
}


def plain(text):
    """An answer without the number that it has in the history, or that a breakpoint has."""
    text = re.sub(r"(?m)^\$\d+ = ", "$ = ", text)
    # What gdb says of itself, npkdebug says of itself
    text = re.sub(r"\b(process|LWP) \d+", r"\1 N", text).replace("GDB", "npkdebug")
    # What it does in Python says so when it goes wrong
    text = re.sub(r"Python Exception <class '[\w.]+'>: [^\n]*\nError occurred in Python: ", "", text)
    # It wonders about the tables of functions that Rust has
    text = re.sub(r"warning: \((Internal error|Error): pc [^\n]*\n", "", text)
    # A table is as wide as those numbers are long
    if re.search(r"(?m)^  (Id +Target Id|Num +Description) ", text):
        text = re.sub(r" {2,}", "  ", text)
    return text


def even(name, text):
    """An answer without what's gdb's mistake in this talk."""
    if (name.startswith("folded") or name == "rooms") and text.startswith("Line "):
        # gdb goes over the copies by where it keeps them in its own memory
        text = "\n".join(sorted(text.splitlines()))
    if name == "spaces" and "loaded in linker namespace" in text:
        # In the lists behind the first one, gdb has them in no order
        text = "\n".join(sorted(text.splitlines()))
    if name.startswith("programs"):
        # What the programs say themselves, whenever they come to it. A signal in between has gdb count a hit twice
        text = re.sub(r"(-3 \d+|3 8 2)\n", "", text)
        text = re.sub(r"(?m)^(\t\w+ already hit) \d+ times?$", r"\1", text)
        # gdb names a command that isn't there
        text = text.replace('"set set detach-on-fork"', '"set detach-on-fork"')
    if name == "definitions-clang":
        # `#include "x.h"` is ./x.h for Clang, and gdb leaves that as it is
        text = text.replace("/./", "/")
    if name == "tails":
        # It gives up on the value at the entry if the function ends with a jump into a library (doc 02 §9)
        text = re.sub(r"(says \(s=)s@entry=", r"\1", text)
    if name.startswith("tables of lines"):
        # Where gdb keeps them itself
        text = re.sub(r"linetable: .*\n| \(\(struct \w+ \*\) 0x\w+\)", "", text)
    if name.startswith("lists"):
        # gdb takes `calls.1` for a name of Ada (doc 02 §9)
        text = re.sub(r"(?m)^(0x\w+  \w+)\.\d+$", r"\1", text).replace("nested[calls]", "nested.calls")
    if name == "registers":
        # What's left out (docs/TESTING.md): traces, and the probes of other tools
        text = re.sub(r"(?m)^\$_(probe_arg\w+|sdata|exception) = .*\n", "", text)
    if name.endswith(("scopes-fast", "scopes-clang")):
        # It takes a variable of an inner block, whose code is gone, for the parameter
        text = re.sub(r"level ?= ?(level@entry=)?(<optimized out>|-?\d+)", "level=?", text)
    if name.endswith("rusty-fast"):
        # Of an enum only the part is gone that says which variant it is. gdb reads that as 0
        text = text.replace("self = core::option::Option<&str>::None", "self = <optimized out>")
        # A parameter that's known gives way to a variable of the same name that isn't. And a text is there or not, as a number is
        text = re.sub(r"\b(count|self|n|len|index)( ?= ?)(\d+|0x\w+( <[^>]*>)?|<optimized out>)", r"\1\2?", text).replace("<error reading variable: value has been optimized out>", "<optimized out>")
    if name.endswith("rusty-v0") or name.startswith("insns rusty"):
        # gdb takes the number behind a name for one of Ada (doc 02 §9)
        text = re.sub(r"(\.llvm)\.\d+>", r"\1>", text)
        # Before a pointer to an enum is in its place, gdb wants to see the enum, and says what stands in the way
        text = re.sub(r"\bself=(<error reading variable[^>]*>|0x\w+( <[^>]*>)?)", "self=?", text)
    if name.startswith("views"):
        # Its printer for streams fails, and then it shows what it would without one
        text = re.sub(r"(?m)(^ *stream = |^\$ = )(Python Exception [^\n]*\n)+<incomplete type>", r"\1<incomplete type>", text)
        # That for std::any fails for a pair, and that for std::optional takes a pair for None
        text = re.sub(r"(?m)^d = (Python Exception [^\n]*\n|std::any containing std::pair<int, int> = \{\[contained value\] = \{first = 1,\s+second = 2\}\}$)", "d = ?", text)
        text = re.sub(r"(?m)^(\$|op) = std::optional(?: containing None = (\{first = 1, second = 2\})| = \{\[contained value\] = (\{first = 1, second = 2\})\})", r"\1 = std::optional: \2\3", text)
    if name.endswith("pieces"):
        # The value at the entry, when it's asked for from a call further in
        text = re.sub(r"\bvalue ?= ?(\d+|<optimized out>)", "value=?", text)
    return text
