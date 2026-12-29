import re


class AvlNode:
    def __init__(self, specified_name: str, specified_is_directory: bool, 
                 specified_parent: "AvlNode | None" = None, specified_content: str | None = None) -> None:
        self.name = specified_name
        self.is_directory = specified_is_directory
        self.parent = specified_parent
        self.content = specified_content

        if specified_is_directory:
            self.children_tree = AvlTree()
        else:
            self.children_tree = None

        self.left = None
        self.right = None
        self.height = 1

    def _calculate_height(self) -> None:
        left_height = self.left.height if self.left is not None else 0
        right_height = self.right.height if self.right is not None else 0
        self.height = 1 + max(left_height, right_height)

    def _get_balance(self) -> int:
        left_height = self.left.height if self.left is not None else 0
        right_height = self.right.height if self.right is not None else 0
        return left_height - right_height

            
class AvlTree:
    def __init__(self, specified_root: AvlNode | None = None) -> None:
        self.root = specified_root

    def _do_turn_if_needed(self, cur_node: AvlNode | None) -> AvlNode:
        if cur_node is None:
            return None

        cur_node._calculate_height()
        balance = cur_node._get_balance()

        if balance > 1:
            if cur_node.left._get_balance() < 0:
                cur_node.left = self._turn_left_at(cur_node.left)

            return self._turn_right_at(cur_node)

        if balance < -1:
            if cur_node.right._get_balance() > 0:
                cur_node.right = self._turn_right_at(cur_node.right)

            return self._turn_left_at(cur_node)

        return cur_node

    def _turn_left_at(self, specified_node: AvlNode) -> AvlNode:
        y_node = specified_node.right
        b_node = y_node.left

        specified_node.right = b_node
        y_node.left = specified_node

        specified_node._calculate_height()
        y_node._calculate_height()
        return y_node

    def _turn_right_at(self, specified_node: AvlNode) -> AvlNode:
        y_node = specified_node.left
        b_node = y_node.right

        specified_node.left = b_node
        y_node.right = specified_node

        specified_node._calculate_height()
        y_node._calculate_height()
        return y_node

    def _insert_recursive(self, new_node: AvlNode, cur_node: AvlNode) -> tuple[bool, AvlNode]:
        if cur_node is None:
            return True, new_node

        if new_node.name == cur_node.name:
            return False, cur_node

        is_inserted = False

        if new_node.name < cur_node.name:
            is_inserted, cur_node.left = self._insert_recursive(new_node, cur_node.left)
        else:
            is_inserted, cur_node.right = self._insert_recursive(new_node, cur_node.right)

        if not is_inserted:
            return False, cur_node

        cur_node = self._do_turn_if_needed(cur_node)
        return True, cur_node

    def insert(self, new_node: AvlNode) -> bool:
        is_inserted, new_root = self._insert_recursive(new_node, self.root)
        self.root = new_root
        return is_inserted

    def _find(self, node_name: str) -> AvlNode | None:
        cur_node = self.root

        while cur_node:
            if node_name > cur_node.name:
                cur_node = cur_node.right
            elif node_name < cur_node.name:
                cur_node = cur_node.left
            else:
                return cur_node

        return None

    def in_order_traversal(self, specified_node: AvlNode):
        if specified_node is None:
            return

        yield from self.in_order_traversal(specified_node.left)
        yield specified_node
        yield from self.in_order_traversal(specified_node.right)

    def _remove_recursive(self, cur_node: AvlNode | None, node_name: str) -> tuple[AvlNode | None, AvlNode | None]:
        if cur_node is None:
            return None, None

        if node_name > cur_node.name:
            new_root, removed_node = self._remove_recursive(cur_node.right, node_name)

            if removed_node is None:
                return cur_node, None

            cur_node.right = new_root
            cur_node = self._do_turn_if_needed(cur_node)
            return cur_node, removed_node

        if node_name < cur_node.name:
            new_root, removed_node = self._remove_recursive(cur_node.left, node_name)

            if removed_node is None:
                return cur_node, None

            cur_node.left = new_root
            cur_node = self._do_turn_if_needed(cur_node)
            return cur_node, removed_node

        count_of_sons = 0
        count_of_sons += 1 if cur_node.left else 0
        count_of_sons += 1 if cur_node.right else 0

        if count_of_sons == 0:
            return None, cur_node

        if count_of_sons == 1:
            if cur_node.left:
                replacement = cur_node.left
            else:
                replacement = cur_node.right

            cur_node.left, cur_node.right = None, None
            cur_node.height = 1
            return replacement, cur_node

        right_root, min_node = self._extract_min(cur_node.right)
        min_node.left = cur_node.left
        min_node.right = right_root
        cur_node.left, cur_node.right = None, None
        cur_node.height = 1
        new_root = self._do_turn_if_needed(min_node)
        return new_root, cur_node

    def _extract_min(self, cur_node: AvlNode | None) -> tuple[AvlNode | None, AvlNode | None]:
        if cur_node is None:
            return None, None

        if cur_node.left is None:
            min_node = cur_node
            new_root = cur_node.right
            cur_node.right = None
            cur_node.height = 1
            return new_root, min_node

        new_root, min_node = self._extract_min(cur_node.left)
        cur_node.left = new_root
        cur_node = self._do_turn_if_needed(cur_node)
        return cur_node, min_node

    def remove(self, node_name: str) -> AvlNode | None:
        self.root, removed_node = self._remove_recursive(self.root, node_name)
        return removed_node


class FileSystem:
    def __init__(self):
        self.root = AvlNode("/", True)

    def _resolve_path(self, parsed_path: list[str]) -> tuple[AvlNode | None, str | None]:
        cur_node = self.root

        for component in parsed_path:
            if not cur_node.is_directory:
                return None, "STATE"

            found_node = cur_node.children_tree._find(component)

            if found_node is None:
                return None, "NOT_FOUND"

            cur_node = found_node

        return cur_node, None

    def _resolve_parent(self, parsed_path: list[str]) -> tuple[AvlNode | None, str | None, str | None]:
        cur_node = self.root

        for ind in range(len(parsed_path) - 1):
            if not cur_node.is_directory:
                return None, None, "STATE"

            found_node = cur_node.children_tree._find(parsed_path[ind])

            if found_node is None:
                return None, None, "NOT_FOUND"

            cur_node = found_node

        if not cur_node.is_directory:
            return None, None, "STATE"

        return cur_node, parsed_path[-1], None

    def _parse_path(self, path: str) -> tuple[list[str] | None, str | None]:
        if not path or len(path) > 1024 or path[0] != "/":
            return None, "INPUT"

        if path == "/":
            return [], None

        if path[-1] == "/":
            return None, "INPUT"

        parsed_path = path[1:].split("/")

        for component in parsed_path:
            if component == "" or len(component) > 64:
                return None, "INPUT"

            for char in component:
                code = ord(char)

                if not (48 <= code <= 57 or 65 <= code <= 90 or 97 <= code <= 122
                        or code == 95 or code == 45):
                        return None, "INPUT"

        if len(parsed_path) > 64:
            return None, "RANGE"

        return parsed_path, None

    def mkdir(self, path: str) -> str:
        if path == "/":
            return "EXISTS"

        parsed_path, error = self._parse_path(path)

        if error:
            return error

        parent, name, error = self._resolve_parent(parsed_path)

        if error:
            return error

        new_node = AvlNode(name, True, parent)

        if not parent.children_tree.insert(new_node):
            return "EXISTS"

        return "OK"

    def put(self, path: str, text: str) -> str:
        parsed_path, error = self._parse_path(path)

        if error:
            return error

        if not parsed_path:
            return "STATE"

        parent, name, error = self._resolve_parent(parsed_path)

        if error:
            return error

        found_node = parent.children_tree._find(name)

        if found_node is not None:
            if found_node.is_directory:
                return "STATE"

            found_node.content = text
            return "OK"

        new_node = AvlNode(name, False, parent, text)
        parent.children_tree.insert(new_node)
        return "OK"

    def get(self, path: str) -> str:
        parsed_path, error = self._parse_path(path)

        if error:
            return error

        if not parsed_path:
            return "STATE"

        found_node, error = self._resolve_path(parsed_path)

        if error == "STATE":
            return error

        if error == "NOT_FOUND":
            return "NONE"

        if found_node.is_directory:
            return "STATE"

        return f"VALUE {found_node.content}"

    def ls(self, path: str) -> str:
        parsed_path, error = self._parse_path(path)

        if error:
            return error

        found_node, error = self._resolve_path(parsed_path)

        if error:
            return error

        if not found_node.is_directory:
            return "STATE"

        count_sons = 0

        for _ in found_node.children_tree.in_order_traversal(found_node.children_tree.root):
            count_sons += 1

        if count_sons == 0:
            return "ITEMS 0"

        results = (f"D {node.name}" if node.is_directory else f"F {node.name}"
                  for node in found_node.children_tree.in_order_traversal(found_node.children_tree.root))

        return f"ITEMS {count_sons}\n" + "\n".join(results)

    def _walk_resources(self, directory: AvlNode):
        for node in directory.children_tree.in_order_traversal(directory.children_tree.root):
            yield node

            if node.is_directory:
                yield from self._walk_resources(node)

    def _build_path(self, specified_node: AvlNode) -> str:
        count_components = 0
        cur_node = specified_node

        while cur_node.parent:
            count_components += 1
            cur_node = cur_node.parent

        components = [""] * count_components
        cur_node = specified_node 
        ind = count_components - 1

        while cur_node.parent:
            components[ind] = cur_node.name
            cur_node = cur_node.parent
            ind -= 1

        return "/" + "/".join(components)

    def _merge_sort(self, paths: list[str], temp_buffer: list[str], left_border: int, right_border: int) -> None:
        if right_border - left_border <= 1:
            return

        middle_index = (left_border + right_border) // 2

        self._merge_sort(paths, temp_buffer, left_border, middle_index)
        self._merge_sort(paths, temp_buffer, middle_index, right_border)
        self._merge(paths, temp_buffer, left_border, middle_index, right_border)

    def _merge(self, paths: list[str], temp_buffer: list[str], left_border: int, 
               middle_index: int, right_border: int) -> None:
        left_index = left_border
        right_index = middle_index
        buffer_index = left_border

        while left_index < middle_index and right_index < right_border:
            if paths[left_index] <= paths[right_index]:
                temp_buffer[buffer_index] = paths[left_index]
                left_index += 1
            else:
                temp_buffer[buffer_index] = paths[right_index]
                right_index += 1

            buffer_index += 1

        while left_index < middle_index:
            temp_buffer[buffer_index] = paths[left_index]
            left_index += 1
            buffer_index += 1

        while right_index < right_border:
            temp_buffer[buffer_index] = paths[right_index]
            right_index += 1
            buffer_index += 1

        for index in range(left_border, right_border):
            paths[index] = temp_buffer[index]

    def find(self, name: str) -> str:
        count_founded = 0

        for node in self._walk_resources(self.root):
            if node.name == name:
                count_founded += 1

        if count_founded == 0:
            return "ITEMS 0"

        paths = [""] * count_founded
        ind = 0

        for node in self._walk_resources(self.root):
            if node.name == name:
                paths[ind] = self._build_path(node)
                ind += 1
        
        temp_buffer = [""] * count_founded
        self._merge_sort(paths, temp_buffer, 0, count_founded)
        return f"ITEMS {count_founded}\n" + "\n".join(paths)

    def _clear_subtree(self, specified_node: AvlNode) -> None:
        if specified_node.is_directory:
            self._clear_avl_nodes(specified_node.children_tree.root)
            specified_node.children_tree.root = None

        specified_node.parent = None
        specified_node.left = None
        specified_node.right = None
        specified_node.height = 1

    def _clear_avl_nodes(self, specified_node: AvlNode) -> None:
        if specified_node is None:
            return

        temp_left = specified_node.left
        temp_right = specified_node.right

        self._clear_avl_nodes(temp_left)
        self._clear_avl_nodes(temp_right)
        self._clear_subtree(specified_node)

    def rm(self, path: str) -> str:
        parsed_path, error = self._parse_path(path)

        if error:
            return error

        if not parsed_path:
            return "STATE"

        parent, name, error = self._resolve_parent(parsed_path)

        if error:
            return error

        removed_node = parent.children_tree.remove(name)

        if removed_node is None:
            return "NOT_FOUND"

        self._clear_subtree(removed_node)
        return "OK"

    def _is_inside_subtree(self, src_node: AvlNode, dst_parent: AvlNode) -> bool:
        cur_node = dst_parent

        while cur_node:
            if cur_node is src_node:
                return True

            cur_node = cur_node.parent

        return False

    def mv(self, src_path: str, dst_path: str) -> str:
        parsed_src_path, error = self._parse_path(src_path)

        if error:
            return error

        parsed_dst_path, error = self._parse_path(dst_path)

        if error:
            return error

        src_node, error = self._resolve_path(parsed_src_path)

        if error:
            return error

        if src_node is self.root:
            return "STATE"

        if not parsed_dst_path:
            return "EXISTS"

        dst_parent_node, dst_name, error = self._resolve_parent(parsed_dst_path)

        if error:
            return error 

        found_node = dst_parent_node.children_tree._find(dst_name)

        if found_node is not None:
            return "EXISTS"

        if self._is_inside_subtree(src_node, dst_parent_node):
            return "STATE"

        old_parent = src_node.parent
        old_parent.children_tree.remove(src_node.name)
        src_node.name = dst_name 
        src_node.parent = dst_parent_node
        dst_parent_node.children_tree.insert(src_node)
        return "OK"


def _is_valid_token(token: str) -> bool:
    if not token or len(token) > 64:
        return False

    for char in token:
        code = ord(char)

        if not (48 <= code <= 57 or 65 <= code <= 90 or 97 <= code <= 122 or code == 95 or code == 45):
            return False

    return True

def _parse_command_line(line: str) -> tuple[str | None, list[str] | None, str | None]:
    line = line.rstrip("\r\n")
    parts = re.findall(r"[^ \t]+", line)

    if not parts:
        return None, None, "INPUT"

    command = parts[0]

    if command not in ("MKDIR", "PUT", "GET", "LS", "RM", "MV", "FIND"):
        return None, None, "COMMAND"

    if command == "PUT" or command == "MV":
        expected_count = 3
    else:
        expected_count = 2

    if len(parts) != expected_count:
        return None, None, "INPUT"

    if expected_count == 3:
        arguments = [parts[1], parts[2]]
    else:
        arguments = [parts[1]]

    if command == "PUT":
        if not _is_valid_token(arguments[1]):
            return None, None, "INPUT"

    if command == "FIND":
        if not _is_valid_token(arguments[0]):
            return None, None, "INPUT"

    return command, arguments, None

def _is_valid_integer_token(token: str) -> bool:
    if not token:
        return False

    start_index = 1 if token[0] == "-" else 0

    if start_index == len(token):
        return False

    for index in range(start_index, len(token)):
        code = ord(token[index])

        if not 48 <= code <= 57:
            return False

    return True

def _read_integer_token() -> str | None:
    try:
        line = input()
    except EOFError:
        return None

    token = line.strip(" \t\r")

    if not _is_valid_integer_token(token):
        return None

    return token

def _normalize_integer_token(token: str) -> str:
    is_negative = token[0] == "-"

    if is_negative:
        digits = token[1:]
    else:
        digits = token

    digits = digits.lstrip("0")

    if not digits:
        return "0"

    if is_negative:
        return "-" + digits

    return digits

def _print_help() -> None:
    print(
        "MKDIR path - create a directory\n"
        "PUT path text - create a file or replace its content\n"
        "GET path - read file content\n"
        "LS path - list immediate directory children\n"
        "RM path - remove an object and its descendants\n"
        "MV src dst - move or rename an object\n"
        "FIND name - find all objects with the exact name"
    )

def _execute_command(file_system: FileSystem, command_name: str, command_arguments: list[str]) -> str:
    if command_name == "MKDIR":
        command_result = file_system.mkdir(command_arguments[0])

    elif command_name == "PUT": 
        command_result = file_system.put(command_arguments[0], command_arguments[1])

    elif command_name == "GET":
        command_result = file_system.get(command_arguments[0])

    elif command_name == "LS":
        command_result = file_system.ls(command_arguments[0])

    elif command_name == "RM":
        command_result = file_system.rm(command_arguments[0])

    elif command_name == "MV":
        command_result = file_system.mv(command_arguments[0], command_arguments[1])

    elif command_name == "FIND":
        command_result = file_system.find(command_arguments[0])

    else:
        return "Error: COMMAND"

    if (command_result == "COMMAND" or command_result == "INPUT" or command_result == "RANGE" or
        command_result == "NOT_FOUND" or command_result == "EXISTS" or command_result == "EMPTY" or
        command_result == "STATE"):
        return f"Error: {command_result}"

    return command_result

def _read_mode() -> str | None:
    mode_text = _read_integer_token()

    if mode_text is None:
        return None

    return _normalize_integer_token(mode_text)

def _read_command_count() -> int | None:
    command_count_text = _read_integer_token()

    if command_count_text is None:
        return None

    normalized_count = _normalize_integer_token(command_count_text)

    if normalized_count.startswith("-"):
        return None

    if (len(normalized_count) > 6 or (len(normalized_count) == 6 and normalized_count > "100000")):
        return None

    return int(normalized_count)

def _process_command_line(file_system: FileSystem, command_line: str) -> str:
    command_name, command_arguments, parse_error = _parse_command_line(command_line)

    if parse_error is not None:
        return f"Error: {parse_error}"

    return _execute_command(file_system, command_name, command_arguments)

def _process_commands(file_system: FileSystem, command_count: int) -> None:
    for _ in range(command_count):
        try:
            command_line = input()
        except EOFError:
            print("Error: INPUT")
            return

        command_result = _process_command_line(file_system, command_line)
        print(command_result)

def _run_program() -> None:
    mode = _read_mode()

    if mode is None:
        print("Error: INPUT")
        return

    if mode == "6":
        _print_help()
        return

    if mode != "1":
        print("Error: COMMAND")
        return

    command_count = _read_command_count()

    if command_count is None:
        print("Error: INPUT")
        return

    file_system = FileSystem()

    _process_commands(file_system, command_count)

def main() -> None:
    print("Course work for option 5.7, created by Aleksey Banin.")

    _run_program()


if __name__ == "__main__":
    main()
