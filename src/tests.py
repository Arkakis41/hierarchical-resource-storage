import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

from main import AvlNode, AvlTree, FileSystem, _parse_command_line


ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "src" / "main.py"
BANNER = "Course work for option 5.7, created by Aleksey Banin."


def make_tree(keys):
    tree = AvlTree()
    nodes = {}
    for key in keys:
        node = AvlNode(key, False)
        assert tree.insert(node)
        nodes[key] = node
    return tree, nodes


def check_tree(tree, expected_keys):
    actual_keys = []

    def visit(node, lower=None, upper=None):
        if node is None:
            return 0

        if lower is not None:
            assert lower < node.name
        if upper is not None:
            assert node.name < upper

        left_height = visit(node.left, lower, node.name)
        actual_keys.append(node.name)
        right_height = visit(node.right, node.name, upper)

        assert abs(left_height - right_height) <= 1
        assert node.height == 1 + max(left_height, right_height)
        return node.height

    visit(tree.root)
    assert actual_keys == sorted(expected_keys)


def test_empty_avl_tree():
    tree = AvlTree()
    assert tree.root is None
    assert tree._find("missing") is None
    assert tree.remove("missing") is None
    check_tree(tree, [])


def test_avl_insert_find_and_duplicate():
    tree = AvlTree()
    first = AvlNode("b", False)

    assert tree.insert(first) is True
    assert tree._find("b") is first
    assert tree._find("missing") is None

    for key in ("a", "c"):
        assert tree.insert(AvlNode(key, False)) is True

    duplicate = AvlNode("b", False)
    assert tree.insert(duplicate) is False
    assert tree._find("b") is first
    check_tree(tree, "abc")


@pytest.mark.parametrize(
    "keys, expected_root",
    [("cba", "b"), ("abc", "b"), ("cab", "b"), ("acb", "b")],
    ids=["left-left", "right-right", "left-right", "right-left"],
)
def test_avl_insert_rotations(keys, expected_root):
    tree, _ = make_tree(keys)
    assert tree.root.name == expected_root
    check_tree(tree, keys)


@pytest.mark.parametrize(
    "keys, key",
    [
        ("a", "a"),
        ("ba", "b"),
        ("ab", "a"),
        ("bac", "b"),
        ("dbfaceg", "d"),
        ("abcdefgh", "a"),
        ("abcdefgh", "h"),
    ],
)
def test_avl_remove(keys, key):
    tree, nodes = make_tree(keys)
    removed = tree.remove(key)

    assert removed is nodes[key]
    assert tree._find(key) is None
    check_tree(tree, set(keys) - {key})


    assert tree.insert(removed) is True
    check_tree(tree, set(keys))


def test_avl_remove_missing_does_not_change_tree():
    tree, nodes = make_tree("dbfaceg")
    assert tree.remove("missing") is None
    check_tree(tree, "abcdefg")
    for key, node in nodes.items():
        assert tree._find(key) is node


def test_avl_many_nodes_and_repeated_removals():
    keys = [f"{index:04d}" for index in range(1500)]
    tree, _ = make_tree(keys)
    check_tree(tree, keys)

    for key in keys[::2]:
        assert tree.remove(key) is not None
    check_tree(tree, keys[1::2])

    for key in keys[1::2]:
        assert tree._find(key) is not None
    for key in keys[::2]:
        assert tree._find(key) is None


def test_initial_state_and_root_rules():
    fs = FileSystem()
    assert fs.root.name == "/"
    assert fs.root.is_directory is True
    assert fs.root.parent is None
    assert fs.ls("/") == "ITEMS 0"

    assert fs.mkdir("/") == "EXISTS"
    assert fs.put("/", "value") == "STATE"
    assert fs.get("/") == "STATE"
    assert fs.rm("/") == "STATE"
    assert fs.mv("/", "/new") == "STATE"


def test_mkdir_put_get_and_replace_content():
    fs = FileSystem()
    assert fs.mkdir("/assets") == "OK"
    assert fs.mkdir("/assets/images") == "OK"
    assert fs.put("/assets/images/logo", "first") == "OK"
    assert fs.get("/assets/images/logo") == "VALUE first"

    assert fs.put("/assets/images/logo", "updated") == "OK"
    assert fs.get("/assets/images/logo") == "VALUE updated"


    assert fs.mkdir("/assets/images/logo") == "EXISTS"
    assert fs.put("/assets/images", "text") == "STATE"


def test_parent_must_exist_and_be_a_directory():
    fs = FileSystem()
    assert fs.mkdir("/folder") == "OK"
    assert fs.put("/folder/file", "data") == "OK"

    assert fs.mkdir("/missing/child") == "NOT_FOUND"
    assert fs.put("/missing/file", "data") == "NOT_FOUND"
    assert fs.mkdir("/folder/file/child") == "STATE"
    assert fs.put("/folder/file/child", "data") == "STATE"


def test_get_distinguishes_missing_path_from_file_in_path():
    fs = FileSystem()
    assert fs.mkdir("/folder") == "OK"
    assert fs.put("/folder/file", "data") == "OK"

    assert fs.get("/does-not-exist") == "NONE"
    assert fs.get("/folder/missing") == "NONE"
    assert fs.get("/folder/file/child") == "STATE"
    assert fs.get("/folder") == "STATE"
    assert fs.get("/folder/file") == "VALUE data"


def test_ls_sorts_files_and_directories_together_by_ascii_name():
    fs = FileSystem()
    assert fs.mkdir("/folder") == "OK"
    assert fs.put("/folder/z", "z-data") == "OK"
    assert fs.mkdir("/folder/a") == "OK"
    assert fs.put("/folder/A", "A-data") == "OK"
    assert fs.mkdir("/folder/m") == "OK"

    assert fs.ls("/folder") == "ITEMS 4\nF A\nD a\nD m\nF z"
    assert fs.ls("/folder/z") == "STATE"
    assert fs.ls("/missing") == "NOT_FOUND"


def test_find_uses_exact_name_and_returns_full_sorted_paths():
    fs = FileSystem()
    assert fs.mkdir("/b") == "OK"
    assert fs.mkdir("/a") == "OK"
    assert fs.mkdir("/a/item") == "OK"
    assert fs.put("/a/item/item", "one") == "OK"
    assert fs.put("/b/item", "two") == "OK"
    assert fs.put("/b/item2", "three") == "OK"

    assert fs.find("item") == "ITEMS 3\n/a/item\n/a/item/item\n/b/item"
    assert fs.find("item2") == "ITEMS 1\n/b/item2"
    assert fs.find("missing") == "ITEMS 0"


def test_rm_removes_file_and_entire_directory_subtree():
    fs = FileSystem()
    assert fs.mkdir("/a") == "OK"
    assert fs.mkdir("/a/b") == "OK"
    assert fs.mkdir("/a/b/c") == "OK"
    assert fs.put("/a/b/c/file", "data") == "OK"
    assert fs.put("/a/keep", "safe") == "OK"

    assert fs.rm("/a/b") == "OK"
    assert fs.get("/a/b/c/file") == "NONE"
    assert fs.find("b") == "ITEMS 0"
    assert fs.ls("/a") == "ITEMS 1\nF keep"

    assert fs.rm("/a/keep") == "OK"
    assert fs.rm("/a") == "OK"
    assert fs.ls("/") == "ITEMS 0"


def test_rm_missing_and_invalid_parent():
    fs = FileSystem()
    assert fs.mkdir("/a") == "OK"
    assert fs.put("/a/file", "data") == "OK"

    assert fs.rm("/missing") == "NOT_FOUND"
    assert fs.rm("/missing/child") == "NOT_FOUND"
    assert fs.rm("/a/file/child") == "STATE"
    assert fs.get("/a/file") == "VALUE data"


def test_mv_renames_file_and_preserves_content():
    fs = FileSystem()
    assert fs.mkdir("/source") == "OK"
    assert fs.mkdir("/target") == "OK"
    assert fs.put("/source/old", "payload") == "OK"

    assert fs.mv("/source/old", "/target/new") == "OK"
    assert fs.get("/source/old") == "NONE"
    assert fs.get("/target/new") == "VALUE payload"
    assert fs.find("new") == "ITEMS 1\n/target/new"


def test_mv_moves_directory_with_all_descendants():
    fs = FileSystem()
    assert fs.mkdir("/old") == "OK"
    assert fs.mkdir("/old/sub") == "OK"
    assert fs.mkdir("/old/sub/inner") == "OK"
    assert fs.put("/old/sub/inner/file", "payload") == "OK"
    assert fs.mkdir("/target") == "OK"

    assert fs.mv("/old/sub", "/target/renamed") == "OK"
    assert fs.get("/target/renamed/inner/file") == "VALUE payload"
    assert fs.find("renamed") == "ITEMS 1\n/target/renamed"
    assert fs.find("sub") == "ITEMS 0"
    assert fs.ls("/old") == "ITEMS 0"


def test_mv_can_move_object_between_names_in_the_same_directory():
    fs = FileSystem()
    assert fs.put("/old", "value") == "OK"
    assert fs.mv("/old", "/new") == "OK"
    assert fs.get("/old") == "NONE"
    assert fs.get("/new") == "VALUE value"


def test_mv_errors_do_not_change_any_objects():
    fs = FileSystem()
    assert fs.mkdir("/a") == "OK"
    assert fs.mkdir("/a/child") == "OK"
    assert fs.put("/a/file", "original") == "OK"
    assert fs.mkdir("/b") == "OK"

    before_root = fs.ls("/")
    before_a = fs.ls("/a")
    before_file = fs.get("/a/file")

    assert fs.mv("/a", "/a") == "EXISTS"
    assert fs.mv("/a", "/a/new") == "STATE"
    assert fs.mv("/a", "/a/child/new") == "STATE"


    assert fs.ls("/") == before_root
    assert fs.ls("/a") == before_a
    assert fs.get("/a/file") == before_file


    assert fs.mv("/a", "/b/child") == "OK"
    assert fs.ls("/") == "ITEMS 1\nD b"
    assert fs.ls("/b") == "ITEMS 1\nD child"
    assert fs.get("/b/child/file") == "VALUE original"


def test_mv_error_precedence_and_no_partial_change():
    fs = FileSystem()
    assert fs.mkdir("/a") == "OK"
    assert fs.put("/file", "data") == "OK"


    assert fs.mv("/missing", "/also-missing/target") == "NOT_FOUND"

    assert fs.mv("/a", "/also-missing/target") == "NOT_FOUND"

    assert fs.mv("/a", "/file/child") == "STATE"

    assert fs.mv("/a", "/") == "EXISTS"

    assert fs.ls("/") == "ITEMS 2\nD a\nF file"
    assert fs.get("/file") == "VALUE data"
    assert fs.ls("/a") == "ITEMS 0"


def test_path_format_validation():
    fs = FileSystem()
    invalid_paths = [
        "",
        "relative",
        "//a",
        "/a/",
        "/a//b",
        "/a b",
        "/a\tb",
        "/a!",
        "/é",
        "/.",
        "/..",
        "/" + "a" * 65,
    ]

    for path in invalid_paths:
        assert fs.mkdir(path) == "INPUT", path


def test_path_length_and_depth_boundaries():
    fs = FileSystem()


    path_1024 = "/" + "/".join(["a" * 63] * 16)
    assert len(path_1024) == 1024
    parsed, error = fs._parse_path(path_1024)
    assert error is None
    assert len(parsed) == 16

    parsed, error = fs._parse_path(path_1024 + "a")
    assert parsed is None and error == "INPUT"

    path_64 = "/" + "/".join(["a"] * 64)
    parsed, error = fs._parse_path(path_64)
    assert error is None and len(parsed) == 64

    path_65 = "/" + "/".join(["a"] * 65)
    parsed, error = fs._parse_path(path_65)
    assert parsed is None and error == "RANGE"

    parsed, error = fs._parse_path("/" + "a" * 64)
    assert error is None and parsed == ["a" * 64]


def test_many_children_remain_sorted_and_searchable():
    fs = FileSystem()
    assert fs.mkdir("/d") == "OK"
    names = [f"item{index:04d}" for index in range(1200)]

    for name in reversed(names):
        assert fs.put(f"/d/{name}", name) == "OK"

    listing = fs.ls("/d").splitlines()
    assert listing[0] == f"ITEMS {len(names)}"
    assert listing[1:] == [f"F {name}" for name in names]

    assert fs.get("/d/item0000") == "VALUE item0000"
    assert fs.get("/d/item1199") == "VALUE item1199"
    assert fs.find("item0500") == "ITEMS 1\n/d/item0500"


@pytest.mark.parametrize(
    "line, expected",
    [
        ("MKDIR /a", ("MKDIR", ["/a"], None)),
        ("PUT /a value", ("PUT", ["/a", "value"], None)),
        ("MV /a /b", ("MV", ["/a", "/b"], None)),
        ("  PUT\t/a\tvalue  ", ("PUT", ["/a", "value"], None)),
        ("   ", (None, None, "INPUT")),
        ("MKDIR", (None, None, "INPUT")),
        ("GET /a extra", (None, None, "INPUT")),
        ("PUT /a value extra", (None, None, "INPUT")),
        ("PUT /a bad!", (None, None, "INPUT")),
        ("PUT /a " + "v" * 65, (None, None, "INPUT")),
        ("FIND bad!", (None, None, "INPUT")),
        ("unknown", (None, None, "COMMAND")),
        ("mkdir /a", (None, None, "COMMAND")),
    ],
)
def test_parse_command_line(line, expected):
    assert _parse_command_line(line) == expected


def test_process_command_after_an_error_keeps_running():
    fs = FileSystem()
    assert fs.mkdir("/a") == "OK"
    assert fs.put("/a/file", "safe") == "OK"

    from main import _process_command_line

    assert _process_command_line(fs, "PUT /a/file bad! extra") == "Error: INPUT"
    assert _process_command_line(fs, "GET /a/file") == "VALUE safe"
    assert _process_command_line(fs, "UNKNOWN anything") == "Error: COMMAND"
    assert _process_command_line(fs, "GET /a/file") == "VALUE safe"


def run_cli(input_text):
    result = subprocess.run(
        [sys.executable, str(MAIN)],
        input=input_text,
        text=True,
        capture_output=True,
        timeout=15,
        cwd=ROOT / "src",
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""

    output_lines = result.stdout.splitlines()
    assert output_lines, "stdout is empty"
    assert output_lines[0] == BANNER
    return output_lines[1:]


def run_commands(commands, expected):
    input_lines = ["1", str(len(commands)), *commands]
    assert run_cli("\n".join(input_lines) + "\n") == expected


def test_cli_example_create_move_find():
    run_commands(
        [
            "MKDIR /a",
            "PUT /a/x hello",
            "MKDIR /b",
            "MV /a/x /b/y",
            "LS /b",
            "GET /b/y",
            "FIND y",
        ],
        ["OK", "OK", "OK", "OK", "ITEMS 1", "F y", "VALUE hello", "ITEMS 1", "/b/y"],
    )


def test_cli_example_recursive_remove():
    run_commands(
        [
            "MKDIR /a",
            "MKDIR /a/b",
            "PUT /a/b/x data",
            "RM /a",
            "LS /",
            "GET /a/b/x",
        ],
        ["OK", "OK", "OK", "OK", "ITEMS 0", "NONE"],
    )


def test_cli_errors_and_state_preservation():
    run_commands(
        [
            "MKDIR /a",
            "PUT /a/file original",
            "PUT /missing/file data",
            "GET /a/file",
            "MV /a /a/child",
            "GET /a/file",
            "RM /missing",
            "LS /a",
        ],
        [
            "OK",
            "OK",
            "Error: NOT_FOUND",
            "VALUE original",
            "Error: STATE",
            "VALUE original",
            "Error: NOT_FOUND",
            "ITEMS 1",
            "F file",
        ],
    )


def test_cli_mode_six_prints_help_and_exits():
    lines = run_cli("6\n")
    assert len(lines) >= 7
    assert any(line.startswith("MKDIR path") for line in lines)
    assert any(line.startswith("PUT path text") for line in lines)
    assert any(line.startswith("GET path") for line in lines)
    assert any(line.startswith("LS path") for line in lines)
    assert any(line.startswith("RM path") for line in lines)
    assert any(line.startswith("MV src dst") for line in lines)
    assert any(line.startswith("FIND name") for line in lines)


@pytest.mark.parametrize("input_text", ["", "abc\n", "1\nabc\n", "1\n-1\n", "1\n100001\n"])
def test_cli_invalid_mode_or_command_count(input_text):
    assert run_cli(input_text) == ["Error: INPUT"]


def test_cli_unknown_mode():
    assert run_cli("8\n") == ["Error: COMMAND"]
    assert run_cli("999\n") == ["Error: COMMAND"]


def test_cli_zero_commands_prints_only_banner():
    assert run_cli("1\n0\n") == []


def test_cli_eof_before_all_commands_prints_one_input_error():
    assert run_cli("1\n3\nMKDIR /a\nPUT /a/file data\n") == ["OK", "OK", "Error: INPUT"]


def test_cli_whitespace_and_crlf_input():
    input_text = "1\r\n4\r\n  MKDIR\t/a  \r\nPUT   /a/file\tdata\r\nGET /a/file\r\nLS /a\r\n"
    assert run_cli(input_text) == ["OK", "OK", "VALUE data", "ITEMS 1", "F file"]


def test_cli_many_commands_in_one_run():
    commands = ["MKDIR /d"]
    commands.extend(f"PUT /d/k{index:04d} v{index:04d}" for index in range(1000))
    commands.extend(f"GET /d/k{index:04d}" for index in range(1000))

    expected = ["OK"] + ["OK"] * 1000 + [f"VALUE v{index:04d}" for index in range(1000)]
    run_commands(commands, expected)


class ReferenceFileSystem:
    def __init__(self):
        self.nodes = {(): ("D", None)}

    def _resolve(self, path):
        current = ()
        for component in path:
            if self.nodes[current][0] != "D":
                return None, "STATE"
            current += (component,)
            if current not in self.nodes:
                return None, "NOT_FOUND"
        return self.nodes[current], None

    def _resolve_parent(self, path):
        parent = path[:-1]
        if parent:
            parent_info, error = self._resolve(parent)
            if error is not None:
                return None, None, error
        else:
            parent_info = self.nodes[()]

        if parent_info[0] != "D":
            return None, None, "STATE"

        return parent, path[-1], None

    def mkdir(self, path):
        if not path:
            return "EXISTS"

        parent, name, error = self._resolve_parent(path)
        if error is not None:
            return error

        target = parent + (name,)
        if target in self.nodes:
            return "EXISTS"

        self.nodes[target] = ("D", None)
        return "OK"

    def put(self, path, content):
        if not path:
            return "STATE"

        parent, name, error = self._resolve_parent(path)
        if error is not None:
            return error

        target = parent + (name,)
        if target in self.nodes:
            if self.nodes[target][0] == "D":
                return "STATE"
            self.nodes[target] = ("F", content)
            return "OK"

        self.nodes[target] = ("F", content)
        return "OK"

    def get(self, path):
        if not path:
            return "STATE"

        result, error = self._resolve(path)
        if error == "STATE":
            return "STATE"
        if error == "NOT_FOUND":
            return "NONE"
        if result[0] == "D":
            return "STATE"
        return "VALUE " + result[1]

    def ls(self, path):
        result, error = self._resolve(path)
        if error is not None:
            return error
        if result[0] != "D":
            return "STATE"

        children = [
            (node_path[-1], node_data[0])
            for node_path, node_data in self.nodes.items()
            if len(node_path) == len(path) + 1 and node_path[:-1] == path
        ]
        children.sort(key=lambda item: item[0])
        lines = [f"{'D' if kind == 'D' else 'F'} {name}" for name, kind in children]
        return "ITEMS " + str(len(lines)) + ("\n" + "\n".join(lines) if lines else "")

    def rm(self, path):
        if not path:
            return "STATE"

        parent, name, error = self._resolve_parent(path)
        if error is not None:
            return error

        target = parent + (name,)
        if target not in self.nodes:
            return "NOT_FOUND"

        self.nodes = {
            node_path: node_data
            for node_path, node_data in self.nodes.items()
            if node_path[:len(target)] != target
        }
        return "OK"

    def mv(self, source, destination):
        source_data, error = self._resolve(source)
        if error is not None:
            return error
        if not source:
            return "STATE"
        if not destination:
            return "EXISTS"

        destination_parent, destination_name, error = self._resolve_parent(destination)
        if error is not None:
            return error

        target = destination_parent + (destination_name,)
        if target in self.nodes:
            return "EXISTS"
        if destination_parent[:len(source)] == source:
            return "STATE"

        updated = {
            node_path: node_data
            for node_path, node_data in self.nodes.items()
            if node_path[:len(source)] != source
        }
        for node_path, node_data in self.nodes.items():
            if node_path[:len(source)] == source:
                updated[target + node_path[len(source):]] = node_data
        self.nodes = updated
        return "OK"

    def find(self, name):
        paths = sorted(
            "/" + "/".join(node_path)
            for node_path in self.nodes
            if node_path and node_path[-1] == name
        )
        return "ITEMS " + str(len(paths)) + ("\n" + "\n".join(paths) if paths else "")


def format_model_path(path):
    return "/" + "/".join(path) if path else "/"


def snapshot_filesystem(file_system):
    snapshot = {(): ("D", None)}

    def inspect_directory(directory, directory_path):
        assert directory.is_directory is True
        assert directory.children_tree is not None

        def inspect_avl(node, lower=None, upper=None):
            if node is None:
                return 0

            assert node.parent is directory
            if lower is not None:
                assert lower < node.name
            if upper is not None:
                assert node.name < upper

            left_height = inspect_avl(node.left, lower, node.name)
            right_height = inspect_avl(node.right, node.name, upper)
            assert abs(left_height - right_height) <= 1
            assert node.height == 1 + max(left_height, right_height)
            return node.height

        inspect_avl(directory.children_tree.root)

        for child in directory.children_tree.in_order_traversal(directory.children_tree.root):
            child_path = directory_path + (child.name,)
            if child.is_directory:
                assert child.children_tree is not None
                snapshot[child_path] = ("D", None)
                inspect_directory(child, child_path)
            else:
                assert child.children_tree is None
                assert child.content is not None
                snapshot[child_path] = ("F", child.content)

    inspect_directory(file_system.root, ())
    return snapshot


def choose_random_path(rng, model, include_root=True):
    paths = list(model.nodes)
    if not include_root:
        paths = [path for path in paths if path]
    return rng.choice(paths) if paths else None


def run_random_model_sequence(seed, steps):
    rng = random.Random(seed)
    file_system = FileSystem()
    model = ReferenceFileSystem()
    names = ("A", "a", "b", "c", "item", "same", "x", "y", "z", "n0", "n1")
    contents = ("v", "data", "payload", "text", "updated", "x0", "x1")
    operations = ("mkdir", "put", "get", "ls", "rm", "mv", "find")
    operation_counts = {operation: 0 for operation in operations}

    for step in range(steps):
        operation = operations[step % len(operations)] if step < len(operations) * 2 else rng.choice(operations)
        operation_counts[operation] += 1
        current_paths = list(model.nodes)
        directories = [path for path, data in model.nodes.items() if data[0] == "D"]
        files = [path for path, data in model.nodes.items() if data[0] == "F"]
        existing_path = choose_random_path(rng, model, include_root=False)
        file_path = rng.choice(files) if files else None
        directory_path = rng.choice(directories)
        random_name = rng.choice(names)
        context = f"seed={seed}, step={step}, operation={operation}"

        if operation in ("mkdir", "put"):
            if rng.random() < 0.75:
                parent = directory_path
            elif file_path is not None:
                parent = file_path
            else:
                parent = directory_path

            siblings = [path[-1] for path in current_paths if len(path) == len(parent) + 1 and path[:-1] == parent]
            name = rng.choice(siblings) if siblings and rng.random() < 0.35 else random_name
            target = parent + (name,)

            if operation == "mkdir":
                actual = file_system.mkdir(format_model_path(target))
                expected = model.mkdir(target)
            else:
                content = rng.choice(contents) + str(rng.randrange(100))
                actual = file_system.put(format_model_path(target), content)
                expected = model.put(target, content)

        elif operation == "get":
            if rng.random() < 0.65 and existing_path is not None:
                target = existing_path
            elif file_path is not None and rng.random() < 0.5:
                target = file_path + (random_name,)
            else:
                target = directory_path + ("missing", random_name)
            actual = file_system.get(format_model_path(target))
            expected = model.get(target)

        elif operation == "ls":
            if rng.random() < 0.7:
                target = choose_random_path(rng, model)
            elif file_path is not None:
                target = file_path
            else:
                target = directory_path + ("missing",)
            actual = file_system.ls(format_model_path(target))
            expected = model.ls(target)

        elif operation == "rm":
            if rng.random() < 0.7 and existing_path is not None:
                target = existing_path
            else:
                target = directory_path + ("missing", random_name)
            actual = file_system.rm(format_model_path(target))
            expected = model.rm(target)

        elif operation == "mv":
            if rng.random() < 0.75 and existing_path is not None:
                source = existing_path
            else:
                source = directory_path + ("missing",)

            if rng.random() < 0.65:
                destination_parent = directory_path
            elif files:
                destination_parent = rng.choice(files)
            else:
                destination_parent = directory_path

            destination_siblings = [
                path[-1]
                for path in current_paths
                if len(path) == len(destination_parent) + 1 and path[:-1] == destination_parent
            ]
            destination_name = (
                rng.choice(destination_siblings)
                if destination_siblings and rng.random() < 0.3
                else random_name
            )
            destination = destination_parent + (destination_name,)
            actual = file_system.mv(format_model_path(source), format_model_path(destination))
            expected = model.mv(source, destination)

        else:
            if rng.random() < 0.7 and existing_path is not None:
                name = existing_path[-1]
            else:
                name = random_name
            actual = file_system.find(name)
            expected = model.find(name)

        assert actual == expected, context
        assert snapshot_filesystem(file_system) == model.nodes, context

    assert all(operation_counts[operation] > 0 for operation in operations)


@pytest.mark.parametrize("seed", [42, 12345, 20261213])
def test_random_operation_sequences_against_reference_model(seed):
    run_random_model_sequence(seed, 1500)


def test_long_mixed_sequence_against_reference_model():
    run_random_model_sequence(987654321, 7000)


def test_maximum_object_count_boundary():
    file_system = FileSystem()
    object_count = 100_000

    for index in range(object_count - 1):
        name = f"n{index:05d}"
        assert file_system.put("/" + name, "v") == "OK"

    node_count = sum(
        1
        for _ in file_system.root.children_tree.in_order_traversal(file_system.root.children_tree.root)
    )
    assert node_count + 1 == object_count
    assert file_system.get("/n00000") == "VALUE v"
    assert file_system.get("/n99998") == "VALUE v"
    assert file_system.rm("/n50000") == "OK"
    assert file_system.get("/n50000") == "NONE"


def test_near_maximum_total_name_and_content_length():
    file_system = FileSystem()
    file_count = 78_124
    content = "x" * 64

    for index in range(file_count):
        name = f"{index:064d}"
        assert file_system.put("/" + name, content) == "OK"

    node_count = sum(
        1
        for _ in file_system.root.children_tree.in_order_traversal(file_system.root.children_tree.root)
    )
    assert node_count == file_count
    assert file_system.get("/" + f"{0:064d}") == "VALUE " + content
    assert file_system.get("/" + f"{file_count - 1:064d}") == "VALUE " + content


def test_maximum_component_length_and_deep_path_operations():
    file_system = FileSystem()
    maximum_component = "a" * 64

    assert file_system.mkdir("/" + maximum_component) == "OK"
    assert file_system.put("/" + maximum_component + "/file", "value") == "OK"
    assert file_system.get("/" + maximum_component + "/file") == "VALUE value"

    deep_path = ""
    for _ in range(64):
        deep_path += "/b"
        assert file_system.mkdir(deep_path) == "OK"

    assert file_system.ls(deep_path) == "ITEMS 0"
    assert file_system.rm("/b") == "OK"
    assert file_system.ls("/") == "ITEMS 1\nD " + maximum_component


def test_maximum_path_length_is_accepted_by_real_operations():
    file_system = FileSystem()
    components = ["a" * 63] * 16
    current_path = ""

    for component in components:
        current_path += "/" + component
        assert file_system.mkdir(current_path) == "OK"

    assert len(current_path) == 1024
    assert file_system.ls(current_path) == "ITEMS 0"
    assert file_system.rm(current_path) == "OK"