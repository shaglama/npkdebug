// A program in Rust with something of everything: structures, enums with data of all layouts, tuples, slices, text, references, boxes, traits, generics, closures and modules.
use std::collections::HashMap;
use std::rc::Rc;

mod shop {
    pub static COUNT: u32 = 3;
    pub static mut CHANGING: i64 = -7;
    pub const LIMIT: usize = 12;
    pub mod deep {
        pub fn rate(by: f64) -> f64 { by * 1.5 }
        pub struct Shelf { pub height: u16, pub wide: bool }
    }
    #[derive(Clone, Copy, PartialEq)]
    pub enum Colour { Red, Green = 4, Blue }
    pub fn shelf() -> deep::Shelf { deep::Shelf { height: 180, wide: true } }
}
use shop::{deep, Colour};

#[derive(Clone)]
struct Point { x: i32, y: i32 }
struct Pair(i8, char);
struct Unit;
struct Holder<T> { inner: T, list: Vec<T> }
struct Borrowed<'a> { text: &'a str, points: &'a [Point], one: &'a mut i32 }
enum Shape { Dot, Circle(f64), Rect { w: u32, h: u32 }, Named(String, Point) }
enum Tree { Leaf(i32), Node(Box<Tree>, Box<Tree>) }
#[repr(u8)]
enum Small { One = 1, Two = 2 }
enum OnlyOne { It(u32) }
enum Never {}
union Either { number: u32, real: f32 }
trait Area { fn area(&self) -> f64; fn twice(&self) -> f64 { self.area() * 2.0 } }
impl Area for Shape {
    fn area(&self) -> f64 {
        match self {
            Shape::Dot => 0.0,
            Shape::Circle(r) => r * r * 3.0,
            Shape::Rect { w, h } => (*w * *h) as f64,
            Shape::Named(_, p) => (p.x * p.y) as f64,
        }
    }
}
impl Area for Point { fn area(&self) -> f64 { (self.x + self.y) as f64 } }
impl Point {
    fn new(x: i32, y: i32) -> Self { Point { x, y } }
    fn moved(&self, by: i32) -> Point { Point { x: self.x + by, y: self.y } }
    fn reset(&mut self) { self.x = 0; }
}
#[inline(never)]
fn stop(n: usize) -> usize { n }
fn largest<T: PartialOrd + Copy>(list: &[T]) -> T {
    let mut best = list[0];
    for &item in list { if item > best { best = item; } }
    best
}
fn total(tree: &Tree) -> i32 {
    match tree { Tree::Leaf(n) => *n, Tree::Node(a, b) => total(a) + total(b) }
}
fn borrowed<'a>(b: &Borrowed<'a>, shapes: &[Shape], area: &dyn Area, by: fn(i32) -> i32) -> usize {
    let sum = b.text.len() + b.points.len() + shapes.len() + area.area() as usize + by(*b.one) as usize;
    stop(sum)
}
fn add_one(n: i32) -> i32 { n + 1 }
fn fails(n: i32) -> Result<i32, String> { if n > 2 { Err(format!("{} is too much", n)) } else { Ok(n) } }
fn main() {
    let small = -5i8; let byte = 200u8; let short = -300i16; let word = 65000u16; let int = -70000i32; let uint = 4000000000u32;
    let long = -5000000000i64; let ulong = 1u64 << 63; let huge = 1i128 << 100; let size = 7usize; let signed = -7isize;
    let single = 1.5f32; let double = -2.25f64; let yes = true; let letter = 'c'; let wide = 'ä'; let far = '\u{1F600}'; let unit = ();
    let p = Point::new(1, -2); let pair = Pair(3, 'x'); let nothing = Unit; let mut n = 10;
    let tuple = (7i64, 'c', true); let nested = ((1, 2), [3, 4]); let one = (5,);
    let text = "a text"; let empty = ""; let umlauts = "wiä\n"; let owned = String::from("owned"); let bytes = b"by\x01tes"; let raw = "say \"hi\"";
    let numbers = [1u8, 2, 3]; let matrix = [[1i32, 2], [3, 4]]; let slice = &numbers[1..]; let points = vec![p.clone(), Point { x: 3, y: 4 }]; let none_yet: Vec<u16> = Vec::new();
    let some = Some(5u32); let none: Option<u32> = None; let boxed = Box::new(42i16); let some_box = Some(Box::new(9)); let no_box: Option<Box<i32>> = None;
    let some_text = Some("t"); let no_text: Option<&str> = None; let good: Result<i32, String> = Ok(3); let bad = fails(4);
    let shapes = [Shape::Dot, Shape::Circle(1.5), Shape::Rect { w: 3, h: 4 }, Shape::Named("name".to_string(), p.clone())];
    let tree = Tree::Node(Box::new(Tree::Leaf(1)), Box::new(Tree::Node(Box::new(Tree::Leaf(2)), Box::new(Tree::Leaf(3)))));
    let colour = Colour::Green; let little = Small::Two; let only = OnlyOne::It(8); let either = Either { number: 1069547520 };
    let holder = Holder { inner: 2.5f32, list: vec![1.0, 2.0] }; let shared = Rc::new(Point { x: 8, y: 9 }); let mut map = HashMap::new(); map.insert("key", 1);
    let r = &p; let rr = &r; let raw_pointer = &p as *const Point; let function = add_one as fn(i32) -> i32; let area: &dyn Area = &shapes[2]; let boxed_area: Box<dyn Area> = Box::new(p.clone());
    let closure = |a: i32| a + p.x; let shelf = shop::shelf(); let mut moving = p.moved(3); moving.reset();
    let b = Borrowed { text, points: &points, one: &mut n };
    let got = borrowed(&b, &shapes, area, function);
    let sum = largest(&[1.5, 2.5]) + largest(&numbers) as f64 + total(&tree) as f64 + closure(1) as f64 + area.twice() + boxed_area.area() + deep::rate(2.0);
    unsafe { shop::CHANGING += shop::COUNT as i64; }
    let done = stop(got + shop::LIMIT + sum as usize);
    println!("{} {} {} {} {} {} {} {} {}", done, small, byte, short, word, int, uint, long, ulong);
    println!("{} {} {} {} {} {} {} {} {} {:?}", huge, size, signed, single, double, yes, letter, wide, far, unit);
    println!("{} {} {} {} {} {} {} {} {}", pair.0, pair.1, tuple.0, nested.0 .0, one.0, empty, umlauts, owned, raw);
    println!("{} {} {} {} {:?} {:?} {} {:?} {:?}", bytes.len(), matrix[1][1], slice[0], none_yet.len(), some, none, boxed, some_box, no_box);
    println!("{:?} {:?} {:?} {:?} {} {} {} {}", some_text, no_text, good, bad, colour as i32, little as u8, match only { OnlyOne::It(n) => n }, unsafe { either.real });
    println!("{} {} {} {} {} {} {} {}", holder.inner, holder.list.len(), shared.y, map["key"], rr.y, unsafe { (*raw_pointer).x }, shelf.height, moving.x);
    let _ = (nothing, shelf.wide, Small::One as u8, Colour::Red == Colour::Blue, None::<Never>.is_some(), Pair(0, 'z').1);
}

// These are only here for a debugger to call: arguments and results of all shapes.
mod called {
    use super::{shop::Colour, Either, Point, Small, Unit};
    pub fn half(n: u32) -> Option<u32> { if n % 2 == 0 { Some(n / 2) } else { None } }
    pub fn find(list: &'static [i64], n: i64) -> Option<&'static i64> { list.iter().find(|x| **x == n) }
    pub fn between(a: Point, b: (i32, i32)) -> Point { Point { x: (a.x + b.0) / 2, y: (a.y + b.1) / 2 } }
    pub fn mixed(a: f64, b: Option<f64>, c: [u8; 3], _: Unit, d: Small) -> (f64, i32) { (a + b.unwrap_or(0.5), c[0] as i32 * 100 + c[2] as i32 + d as i32) }
    pub fn large(list: [i64; 4], colour: Colour, by: i8) -> [i64; 3] { [list[3] * by as i64, colour as i64, list[0]] }
    pub fn small(list: [u8; 3]) -> [u8; 3] { [list[2], list[1], list[0]] }
    pub fn halves(list: [u32; 3]) -> [u32; 3] { [list[2], list[1], list[0]] }
    pub fn text(n: i32, or: &'static str) -> &'static str { if n > 9 { "many" } else { or } }
    pub fn name(n: i32, or: Option<&'static str>) -> Option<&'static str> { if n == 1 { Some("one") } else { or } }
    pub fn either(e: Either) -> f32 { unsafe { e.real } }
    pub fn ordered(a: i32, b: f32) -> Result<i32, f32> { if b > 1.0 { Err(b) } else { Ok(a) } }
    pub fn wide(a: i128, b: bool, c: char) -> (char, bool) { (if a > 5 { c } else { 'n' }, !b) }
    pub fn nothing(_: ()) {}
    #[used]
    pub static LIST: [i64; 3] = [5, 6, 7];
    type Kept = (fn(u32) -> Option<u32>, fn(&'static [i64], i64) -> Option<&'static i64>, fn(Point, (i32, i32)) -> Point,
                 fn(f64, Option<f64>, [u8; 3], Unit, Small) -> (f64, i32), fn([i64; 4], Colour, i8) -> [i64; 3], fn([u8; 3]) -> [u8; 3], fn([u32; 3]) -> [u32; 3],
                 fn(i32, &'static str) -> &'static str, fn(i32, Option<&'static str>) -> Option<&'static str>, fn(Either) -> f32, fn(i32, f32) -> Result<i32, f32>, fn(i128, bool, char) -> (char, bool), fn(()));
    #[used]
    static KEPT: Kept = (half, find, between, mixed, large, small, halves, text, name, either, ordered, wide, nothing);
}
