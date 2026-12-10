import pytest


@pytest.fixture
def symbols(script):
    return script("symbols")


def declared(symbols, path, source):
    found = symbols.declarations(path, source.strip("\n").splitlines())
    return [(d.kind, d.name, d.qualifier, d.line, d.end) for d in found]


def kinds(symbols, path, source):
    found = symbols.declarations(path, source.strip("\n").splitlines())
    return [(d.kind, d.name) for d in found]


def test_rust_items_are_declarations_of_their_kinds(symbols):
    source = """
pub fn serve() {}
pub(crate) struct Service;
enum Mode { On, Off }
pub trait Port {}
type Key = String;
const LIMIT: u32 = 3;
static mut COUNT: usize = 0;
mod engine;
macro_rules! paced { () => {} }
pub async unsafe fn spawn() {}
const fn twice() {}
"""

    assert kinds(symbols, "src/lib.rs", source) == [
        ("function", "serve"),
        ("type", "Service"),
        ("type", "Mode"),
        ("trait", "Port"),
        ("type", "Key"),
        ("constant", "LIMIT"),
        ("constant", "COUNT"),
        ("module", "engine"),
        ("macro", "paced"),
        ("function", "spawn"),
        ("function", "twice"),
    ]


def test_a_function_inside_an_impl_block_is_qualified_by_the_type(symbols):
    source = """
impl Service {
    pub fn serve(&self) {}
}
impl Port for Service {
    fn open(&self) {}
}
impl<'a, T: Clone> Holder<'a, T> {
    fn hold(&self) {}
}
fn free() {}
"""

    assert [
        (name, qualifier)
        for _, name, qualifier, _, _ in declared(symbols, "a.rs", source)
    ] == [
        ("serve", "Service"),
        ("open", "Service"),
        ("hold", "Holder"),
        ("free", ""),
    ]


def test_a_function_inside_a_trait_is_qualified_by_the_trait(symbols):
    source = """
trait Port {
    fn open(&self);
}
"""

    assert declared(symbols, "a.rs", source) == [
        ("trait", "Port", "", 1, 3),
        ("function", "open", "Port", 2, 2),
    ]


def test_a_python_def_in_a_class_is_qualified_and_a_top_level_one_is_not(
    symbols,
):
    source = """
class Service:
    def serve(self):
        return 1

    @property
    def port(self):
        return 2


def free():
    pass
"""

    assert declared(symbols, "a.py", source) == [
        ("class", "Service", "", 1, 7),
        ("function", "serve", "Service", 2, 3),
        ("function", "port", "Service", 6, 7),
        ("function", "free", "", 10, 11),
    ]


def test_python_top_level_constants_are_declarations(symbols):
    source = """
BUDGET = 300_000
LIMIT: int = 3
lower = 1
"""

    assert kinds(symbols, "a.py", source) == [
        ("constant", "BUDGET"),
        ("constant", "LIMIT"),
    ]


def test_javascript_and_typescript_declarations(symbols):
    source = """
export function render(view) {
  return view;
}
async function* pages() {}
export default class Deck {}
const paced = (step) => step + 1;
export const later = async x => x;
let make = function () {};
interface Port { open(): void }
export type Key = string;
const LIMIT = 3;
"""

    assert kinds(symbols, "a.ts", source) == [
        ("function", "render"),
        ("function", "pages"),
        ("class", "Deck"),
        ("function", "paced"),
        ("function", "later"),
        ("function", "make"),
        ("type", "Port"),
        ("type", "Key"),
    ]


def test_a_go_func_with_a_receiver_is_qualified_by_its_type(symbols):
    source = """
func (s *Service) Serve(ctx context.Context) error {
	return nil
}
func (k Key) String() string { return "" }
func Open() {}
type Service struct {
	port int
}
type Key string
type Port interface {
	Open()
}
"""

    assert declared(symbols, "a.go", source) == [
        ("function", "Serve", "Service", 1, 3),
        ("function", "String", "Key", 4, 4),
        ("function", "Open", "", 5, 5),
        ("type", "Service", "", 6, 8),
        ("type", "Key", "", 9, 9),
        ("trait", "Port", "", 10, 12),
    ]


def test_a_shell_function_is_a_declaration(symbols):
    source = """
run_checks() {
  echo "{"
}
function tidy {
  :
}
"""

    assert declared(symbols, "bin/tool.sh", source) == [
        ("function", "run_checks", "", 1, 3),
        ("function", "tidy", "", 4, 6),
    ]


def test_tests_are_declared_as_tests(symbols):
    rust = """
#[test]
fn serves_once() {}

#[tokio::test(flavor = "multi_thread")]
/// Explains itself.
async fn serves_twice() {}

fn helper() {}
"""
    python = """
def test_serves_once():
    pass


def helper():
    pass
"""
    script = """
test('serves once', () => {});
it("serves twice", () => {});
describe('serving', () => {});
"""
    go = """
func TestServes(t *testing.T) {}
"""

    assert kinds(symbols, "a.rs", rust) == [
        ("test", "serves_once"),
        ("test", "serves_twice"),
        ("function", "helper"),
    ]
    assert kinds(symbols, "a.py", python) == [
        ("test", "test_serves_once"),
        ("function", "helper"),
    ]
    assert kinds(symbols, "a.test.js", script) == [
        ("test", "serves once"),
        ("test", "serves twice"),
    ]
    assert kinds(symbols, "a_test.go", go) == [("test", "TestServes")]


def test_a_declaration_inside_a_string_or_a_comment_is_not_one(symbols):
    rust = """
// fn commented() {}
/*
fn blocked() {}
*/
const TEXT: &str = "
fn quoted() {}
";
fn real() {}
"""
    python = '''
"""
def documented():
"""
# def commented():
def real():
    pass
'''

    assert kinds(symbols, "a.rs", rust) == [
        ("constant", "TEXT"),
        ("function", "real"),
    ]
    assert kinds(symbols, "a.py", python) == [("function", "real")]


def test_a_brace_block_ends_at_its_matching_brace(symbols):
    source = r"""
fn braces() {
    let a = "}";
    let b = r#"} "quoted" }"#;
    let c = '}';
    let d = '{';
    // }
    /* } */
    if a.is_empty() {
        println!("{}", b);
    }
}
fn next() {}
"""

    assert declared(symbols, "a.rs", source)[0] == (
        "function",
        "braces",
        "",
        1,
        11,
    )


def test_a_lifetime_is_not_a_char_literal(symbols):
    source = """
fn hold<'a>(text: &'a str) -> &'a str {
    text
}
fn next() {}
"""

    assert declared(symbols, "a.rs", source) == [
        ("function", "hold", "", 1, 3),
        ("function", "next", "", 4, 4),
    ]


def test_a_signature_over_several_lines_finds_its_body(symbols):
    source = """
pub fn serve<T>(
    port: u32,
) -> Result<T, Error>
where
    T: Clone,
{
    body()
}
"""

    assert declared(symbols, "a.rs", source) == [
        ("function", "serve", "", 1, 8),
    ]


def test_a_python_block_ends_before_a_line_no_deeper_than_its_def(symbols):
    source = '''
def serve(
    port,
):
    """Serve.

Unindented docstring text.
"""
    if port:
        return 1

    return 2
# a comment at the margin
VALUE = 3
'''

    assert declared(symbols, "a.py", source)[0] == (
        "function",
        "serve",
        "",
        1,
        11,
    )


def test_a_declaration_with_no_body_ends_on_its_own_line(symbols):
    rust = """
type X = Y;
const N: u32 = 3;
struct Unit;
fn after() {}
"""
    go = """
type Key string

func after() {
}
"""

    assert [end for *_, end in declared(symbols, "a.rs", rust)] == [1, 2, 3, 4]
    assert [end for *_, end in declared(symbols, "a.go", go)] == [1, 4]


def test_an_unbalanced_file_still_yields_every_declaration(symbols):
    source = """
fn whole() {
}
fn broken() {
    if true {
fn last() {
"""

    assert declared(symbols, "a.rs", source) == [
        ("function", "whole", "", 1, 2),
        ("function", "broken", "", 3, 3),
        ("function", "last", "", 5, 5),
    ]


def test_a_file_of_no_known_language_declares_nothing(symbols):
    assert symbols.declarations("CHANGELOG.md", ["fn serve() {}"]) == []


DIFF = {
    "src/serve.rs": {
        "status": "modified",
        "binary": False,
        "full": True,
        "hunks": [
            {
                "o": 1,
                "n": 1,
                "l": [
                    " fn steady() {}",
                    " fn serve() {",
                    "-    old();",
                    "+    new();",
                    " }",
                    "-fn retired() {}",
                    "+fn paced() {}",
                ],
            }
        ],
    },
    "src/added.py": {
        "status": "added",
        "binary": False,
        "full": True,
        "hunks": [{"o": 1, "n": 1, "l": ["+def added():", "+    pass"]}],
    },
    "src/gone.rs": {
        "status": "deleted",
        "binary": False,
        "full": True,
        "hunks": [{"o": 1, "n": 1, "l": ["-fn gone() {}"]}],
    },
    "CHANGELOG.md": {
        "status": "modified",
        "binary": False,
        "full": True,
        "hunks": [{"o": 1, "n": 1, "l": ["+fn paced"]}],
    },
    "assets/logo.png": {
        "status": "added",
        "binary": True,
        "add": 0,
        "del": 0,
        "hunks": [],
    },
    "src/huge.rs": {
        "status": "modified",
        "binary": False,
        "full": False,
        "hunks": [{"o": 9, "n": 9, "l": [" fn partial() {}"]}],
    },
}


def test_the_index_lists_each_changed_file_once_and_declarations_by_it(
    symbols,
):
    index = symbols.index(DIFF)

    assert index["files"] == ["src/serve.rs", "src/added.py", "src/gone.rs"]
    assert [d for d in index["declarations"] if d[1] == "new"] == [
        [0, "new", 1, 1, "function", "steady", ""],
        [0, "new", 2, 4, "function", "serve", ""],
        [0, "new", 5, 5, "function", "paced", ""],
        [1, "new", 1, 2, "function", "added", ""],
    ]


def test_base_declarations_are_indexed_for_changed_and_deleted_files(
    symbols,
):
    index = symbols.index(DIFF)

    assert [d for d in index["declarations"] if d[1] == "old"][-1] == [
        2,
        "old",
        1,
        1,
        "function",
        "gone",
        "",
    ]


def test_a_base_declaration_is_indexed_where_the_head_has_no_twin(symbols):
    base = [d for d in symbols.index(DIFF)["declarations"] if d[0] == 0]

    assert [0, "old", 5, 5, "function", "retired", ""] in base


def test_a_base_declaration_is_indexed_where_it_holds_a_removed_line(
    symbols,
):
    base = [d for d in symbols.index(DIFF)["declarations"] if d[0] == 0]

    assert [0, "old", 2, 4, "function", "serve", ""] in base


def test_a_base_declaration_the_head_keeps_whole_is_left_out(symbols):
    base = [d for d in symbols.index(DIFF)["declarations"] if d[1] == "old"]

    assert not any(d[5] == "steady" for d in base)


def test_nothing_is_left_out_of_a_fresh_index(symbols):
    index = symbols.index(DIFF)

    assert index["outside"] == []
    assert index["dropped"] == {"outside": 0, "old": 0}


def test_the_index_carries_how_to_read_each_language(symbols):
    languages = symbols.index(DIFF)["languages"]

    assert languages["rust"]["suffixes"] == [".rs"]
    assert languages["rust"]["lineComments"] == ["//"]
    assert languages["python"]["lineComments"] == ["#"]
    assert ".tsx" in languages["script"]["suffixes"]


def test_a_binary_file_and_a_file_kept_in_part_are_not_indexed(symbols):
    files = symbols.index(DIFF)["files"]

    assert "assets/logo.png" not in files
    assert "src/huge.rs" not in files


IMPLEMENTED = {
    "src/service.rs": {
        "status": "added",
        "binary": False,
        "full": True,
        "hunks": [
            {
                "o": 1,
                "n": 1,
                "l": [
                    "+pub trait Port {}",
                    "+impl Port for Service {",
                    "+    fn serve() {}",
                    "+    fn stop() {}",
                    "+}",
                ],
            }
        ],
    },
}


def test_an_impl_block_is_indexed_as_the_block_enclosing_its_functions(
    symbols,
):
    rows = symbols.index(IMPLEMENTED)["declarations"]

    assert rows == [
        [0, "new", 1, 1, "trait", "Port", ""],
        [0, "new", 2, 5, "impl", "Service", ""],
        [0, "new", 3, 3, "function", "serve", "Service"],
        [0, "new", 4, 4, "function", "stop", "Service"],
    ]


def test_an_impl_block_declares_nothing(symbols):
    source = "impl Port for Service {\n    fn serve() {}\n}"

    assert kinds(symbols, "src/service.rs", source) == [("function", "serve")]
