from pathlib import Path

from src.main import FileSystem


def execute(file_system, line):
    arguments = line.split()
    command = arguments[0]

    if command == 'MKDIR':
        result = file_system.mkdir(arguments[1])
    elif command == 'PUT':
        result = file_system.put(arguments[1], arguments[2])
    elif command == 'GET':
        result = file_system.get(arguments[1])
    elif command == 'LS':
        result = file_system.ls(arguments[1])
    elif command == 'RM':
        result = file_system.rm(arguments[1])
    elif command == 'MV':
        result = file_system.mv(arguments[1], arguments[2])
    elif command == 'FIND':
        result = file_system.find(arguments[1])
    else:
        raise ValueError(command)

    if result in {
        'COMMAND', 'INPUT', 'RANGE', 'NOT_FOUND',
        'EXISTS', 'EMPTY', 'STATE'
    }:
        return f'Error: {result}'

    return result


def print_hierarchy(file_system, directory, indent=''):
    for node in directory.children_tree.in_order_traversal(directory.children_tree.root):
        parent_path = file_system._build_path(node.parent)

        if node.is_directory:
            print(f'{indent}{node.name}/ [DIR] parent={parent_path}')
            print_hierarchy(file_system, node, indent + '  ')
        else:
            print(
                f'{indent}{node.name} [FILE] content={node.content}, '
                f'parent={parent_path}'
            )


def print_avl_tree(file_system, node, directory, indent='', branch='root'):
    if node is None:
        print(f'{indent}{branch}: None')
        return

    node_type = 'DIR' if node.is_directory else 'FILE'
    parent_path = file_system._build_path(directory)

    if node.is_directory:
        description = f'{node.name}/ [{node_type}]'
    else:
        description = f'{node.name} [{node_type}, content={node.content}]'

    print(
        f'{indent}{branch}: {description} '
        f'(height={node.height}, parent={parent_path})'
    )
    print_avl_tree(file_system, node.left, directory, indent + '  ', 'L')
    print_avl_tree(file_system, node.right, directory, indent + '  ', 'R')


def check_avl(node, directory, lower=None, upper=None):
    if node is None:
        return 0

    assert node.parent is directory
    assert lower is None or lower < node.name
    assert upper is None or node.name < upper

    left_height = check_avl(node.left, directory, lower, node.name)
    right_height = check_avl(node.right, directory, node.name, upper)

    assert abs(left_height - right_height) <= 1
    assert node.height == 1 + max(left_height, right_height)

    return node.height


def print_all_avl_trees(file_system, directory):
    directory_path = file_system._build_path(directory)
    print(f'{directory_path}  (children AVL):')
    check_avl(directory.children_tree.root, directory)
    print_avl_tree(file_system, directory.children_tree.root, directory)

    for node in directory.children_tree.in_order_traversal(directory.children_tree.root):
        if node.is_directory:
            print_all_avl_trees(file_system, node)


def print_state(file_system):
    print('Hierarchy:')
    print('/ [DIR] parent=None')
    print_hierarchy(file_system, file_system.root, '  ')
    print('AVL trees:')
    print_all_avl_trees(file_system, file_system.root)


def main():
    file_system = FileSystem()
    scenario = Path(__file__).with_name('scenario.txt')

    with scenario.open(encoding='utf-8') as file:
        commands = [line.strip() for line in file if line.strip()]

    for step, line in enumerate(commands, 1):
        print(f'\n=== {step}. {line} ===')
        print('Result:', execute(file_system, line))
        print_state(file_system)


if __name__ == '__main__':
    main()