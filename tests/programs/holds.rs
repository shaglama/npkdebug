// The containers of Rust's library, empty and full, for the views.
use std::cell::{Cell, RefCell};
use std::collections::{BTreeMap, BTreeSet, BinaryHeap, HashMap, HashSet, LinkedList, VecDeque};
use std::ffi::{CString, OsString};
use std::num::NonZeroU32;
use std::path::PathBuf;
use std::rc::{Rc, Weak};
use std::sync::atomic::{AtomicBool, AtomicI32, AtomicPtr, AtomicU64, AtomicUsize};
use std::sync::{Arc, Mutex, RwLock};
use std::time::Duration;

#[derive(Debug, Clone, PartialEq)]
struct Point {
    x: i32,
    y: i32,
}
struct Holder {
    name: String,
    list: Vec<u8>,
    map: HashMap<i32, String>,
}
#[inline(never)]
fn stop(list: &Vec<i32>, text: &str, own: String) -> usize {
    list.len() + text.len() + own.len()
}
fn main() {
    let text = String::from("hello");
    let no_text = String::new();
    let long_text = "x".repeat(300);
    let view: &str = "a view";
    let numbers = vec![1, 2, 3];
    let no_numbers: Vec<i32> = Vec::new();
    let many = vec![7u8; 300];
    let words = vec![String::from("one"), String::from("two")];
    let points = vec![Point { x: 1, y: 2 }, Point { x: 3, y: 4 }];
    let nested = vec![vec![1], vec![2, 3], vec![]];
    let units = vec![(), ()];
    let mut queue: VecDeque<i32> = VecDeque::new();
    for i in 0..5 {
        queue.push_back(i);
    }
    queue.pop_front();
    queue.pop_front();
    for i in 5..9 {
        queue.push_back(i);
    }
    let no_queue: VecDeque<i32> = VecDeque::new();
    let mut ages: HashMap<String, i32> = HashMap::new();
    ages.insert("one".into(), 1);
    let no_ages: HashMap<i32, i32> = HashMap::new();
    let mut single: HashSet<i32> = HashSet::new();
    single.insert(42);
    let mut sorted: BTreeMap<i32, String> = BTreeMap::new();
    for i in 0..3 {
        sorted.insert(i, format!("v{}", i));
    }
    let no_sorted: BTreeMap<i32, i32> = BTreeMap::new();
    let mut deep: BTreeMap<i32, i32> = BTreeMap::new();
    for i in 0..40 {
        deep.insert(i, i * i);
    }
    let set: BTreeSet<i32> = [3, 1, 2].into_iter().collect();
    let heap: BinaryHeap<i32> = vec![1, 5, 2].into();
    let linked: LinkedList<i32> = [1, 2].into_iter().collect();
    let boxed = Box::new(5);
    let boxed_point = Box::new(Point { x: 5, y: 6 });
    let boxed_slice: Box<[i32]> = vec![1, 2].into_boxed_slice();
    let boxed_text: Box<str> = "boxed".into();
    let shared = Rc::new(6);
    let other = shared.clone();
    let weak: Weak<i32> = Rc::downgrade(&shared);
    let atomic_shared = Arc::new(Point { x: 7, y: 8 });
    let shared_text: Rc<str> = "rc".into();
    let shared_slice: Arc<[i32]> = vec![1, 2].into();
    let cell = Cell::new(9);
    let ref_cell = RefCell::new(vec![1]);
    let borrowed = RefCell::new(10);
    let borrow = borrowed.borrow();
    let mutex = Mutex::new(11);
    let lock = RwLock::new(12);
    let atomic = AtomicI32::new(13);
    let flag = AtomicBool::new(true);
    let non_zero = NonZeroU32::new(14).unwrap();
    let wait = Duration::from_millis(1500);
    let maybe: Option<String> = Some("some".into());
    let nothing: Option<String> = None;
    let fine: Result<i32, String> = Ok(1);
    let wrong: Result<i32, String> = Err("bad".into());
    let number: Option<i32> = Some(5);
    let maybe_box: Option<Box<i32>> = Some(Box::new(3));
    let os = OsString::from("os");
    let c_text = CString::new("c").unwrap();
    let path = PathBuf::from("/usr/lib");
    let (path_view, os_view, c_view) = (path.as_path(), os.as_os_str(), c_text.as_c_str());
    let no_weak: Weak<i32> = Weak::new();
    let held = Mutex::new(String::from("held"));
    let guard = held.lock().unwrap();
    let read = RwLock::new(vec![1, 2]);
    let readers = (read.read().unwrap(), read.read().unwrap());
    let counters = (AtomicU64::new(1 << 40), AtomicUsize::new(7), AtomicPtr::new(std::ptr::null_mut::<i32>()));
    let nap = Duration::new(3, 70);
    let slice: &[i32] = &numbers[1..];
    let array = [1, 2, 3];
    let tuple = (1, "two", String::from("three"));
    let slice_of_words: &[String] = &words;
    let mut map = HashMap::new();
    map.insert(1, "a".to_string());
    let holder = Holder { name: "h".into(), list: vec![1, 2], map };
    let reference = &numbers;
    let double = &&text;
    let bytes = b"bytes";
    let character = 'c';
    println!("{:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}", path_view, os_view, c_view, no_weak, guard, held, read, readers, counters, nap);
    let n = stop(&numbers, "arg", String::from("own"));
    println!(
        "{} {} {} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
        text, no_text, long_text, view, numbers, no_numbers, many, words, points, nested, units
    );
    println!(
        "{:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
        queue, no_queue, ages, no_ages, single, sorted, no_sorted, deep, set, heap, linked
    );
    println!(
        "{:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}",
        boxed, boxed_point, boxed_slice, boxed_text, shared, other, weak, atomic_shared, shared_text, shared_slice
    );
    println!("{:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?}", cell, ref_cell, borrow, mutex, lock, atomic, flag, non_zero, wait, maybe);
    println!(
        "{:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {:?} {}",
        nothing,
        fine,
        wrong,
        number,
        maybe_box,
        os,
        c_text,
        path,
        slice,
        array,
        tuple,
        slice_of_words,
        holder.name,
        holder.list,
        holder.map,
        reference,
        double,
        n + bytes.len() + character as usize
    );
}
