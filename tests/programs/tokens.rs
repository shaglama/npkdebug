fn main() { }
/* a comment /* with another one */ in it */ let x = 200u8; // and "one" 'more'
/// It says `x`, http://a.b/c and TODO
let text: &'static str = "with \"signs\" and \n"; let raw = r#"a "b" \n"# ; let byte = b'x'; let c = '\'';
fn longest<'a>(x: &'a str, y: &'a str) -> &'a str { if x.len() > 1_000 { x } else { y } }
println!("{} {:?}", 0xffu32, 1.5e-3f64); let v: Vec<u8> = vec![1, 2]; 'outer: loop { break 'outer; }
#[derive(Debug)] pub(crate) struct Point<T> where T: Copy { x: T, y: T } a != b; x!=y;
let long = "goes on
in the next line"; /* over /* two
lines */ or */ let r = r"C:\new"; async fn f() { g().await }
