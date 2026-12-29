import csv
import gc
import math
import os
import platform
import random
import statistics
import time
import tracemalloc
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from src.main import FileSystem


SIZES = (100, 500, 1_000, 2_500, 5_000)
REPEATS = 5
MEMORY_REPEATS = 3
SEED = 20261213
TOKEN_LENGTH = 12
BRANCH_FACTOR = 8
OUTPUT_DIR = Path(__file__).resolve().parent / "benchmark_results"
TEXT_VALUE = "benchmark_value"
REPLACEMENT_VALUE = "replacement_value"

CASE_NAMES = {
    "best": "Лучший: малая глубина и малая ветвистость",
    "average": "Средний: умеренная глубина и ветвистость",
    "worst": "Худший: большая глубина, ветвистость или результат",
}


@dataclass
class PreparedOperation:
    file_system: FileSystem
    action: Callable[[], str]
    metadata: dict


def token(prefix: str, number: int) -> str:
    width = TOKEN_LENGTH - len(prefix)
    return prefix + str(number).zfill(width)[-width:]


def child_path(parent_path: str, name: str) -> str:
    return (parent_path.rstrip("/") + "/" + name) if parent_path != "/" else "/" + name


def require_ok(result: str) -> None:
    if result != "OK":
        raise AssertionError("Ожидался OK, получен " + repr(result))


def add_flat_files(file_system: FileSystem, parent_path: str, count: int,
                   rng: random.Random, prefix: str = "f") -> None:
    indices = list(range(count))
    rng.shuffle(indices)
    for index in indices:
        name = token(prefix, index)
        require_ok(file_system.put(child_path(parent_path, name), "value_" + str(index)))


def add_directory_tree(file_system: FileSystem, base_path: str, directory_count: int,
                       prefix: str = "d") -> tuple[list[str], list[int]]:
    paths = [base_path]
    child_counts = [0]
    parent_index = 0

    for index in range(directory_count):
        while child_counts[parent_index] >= BRANCH_FACTOR:
            parent_index += 1
        parent_path = paths[parent_index]
        name = token(prefix, index)
        path = child_path(parent_path, name)
        require_ok(file_system.mkdir(path))
        child_counts[parent_index] += 1
        paths.append(path)
        child_counts.append(0)

    return paths, child_counts


def add_filler_branch(file_system: FileSystem, base_path: str, count: int,
                      rng: random.Random) -> None:
    if count <= 0:
        return

    directory_count = max(
        0,
        math.ceil((count - BRANCH_FACTOR) / (BRANCH_FACTOR - 1)),
    )
    file_count = count - directory_count
    directory_paths, child_counts = add_directory_tree(
        file_system, base_path, directory_count
    )

    available_parents = [
        index for index, child_count in enumerate(child_counts)
        if child_count < BRANCH_FACTOR
    ]
    rng.shuffle(available_parents)
    parent_position = 0
    file_indices = list(range(file_count))
    rng.shuffle(file_indices)

    for index in file_indices:
        while child_counts[available_parents[parent_position]] >= BRANCH_FACTOR:
            parent_position += 1
        directory_index = available_parents[parent_position]
        parent_path = directory_paths[directory_index]
        name = token("f", index)
        require_ok(file_system.put(
            child_path(parent_path, name), "data_" + str(index)
        ))
        child_counts[directory_index] += 1


def path_depth(path: str) -> int:
    return 0 if path == "/" else len(path.split("/")) - 1


def build_lookup_case(size: int, case: str, seed: int,
                      target_present: bool) -> PreparedOperation:
    rng = random.Random(seed)
    file_system = FileSystem()
    depth = {"best": 1, "average": 8, "worst": 63}[case]
    chain_names = [token("d", index) for index in range(depth)]
    current_path = ""

    for name in chain_names:
        current_path = child_path(current_path or "/", name)
        require_ok(file_system.mkdir(current_path))

    parent_path = current_path
    target_name = "targetfile00" if target_present else "newfile00000"
    available = size - depth - (1 if target_present else 0)

    if case == "best":
        filler_count = 0
    elif case == "average":
        filler_count = max(1, available // 3)
    else:
        filler_count = available

    add_flat_files(file_system, parent_path, filler_count, rng)

    if target_present:
        require_ok(file_system.put(
            child_path(parent_path, target_name), "old_value"
        ))

    remaining = available - filler_count
    if remaining > 0:
        require_ok(file_system.mkdir("/spare"))
        add_filler_branch(file_system, "/spare", remaining - 1, rng)

    target_path = child_path(parent_path, target_name)
    fanout = filler_count + (1 if target_present else 0)
    path_children = max(fanout, 2 if remaining > 0 else 1)
    maximum_children = max(path_children, BRANCH_FACTOR if remaining > 0 else 1)

    return PreparedOperation(
        file_system=file_system,
        action=lambda: "",
        metadata={
            "n": size,
            "h": depth + 1,
            "s": maximum_children,
            "s_path": path_children,
            "L": TOKEN_LENGTH,
            "k": 0,
            "r": 0,
            "m": 0,
            "output_bytes": 0,
            "target_path": target_path,
            "parent_path": parent_path,
        },
    )


def prepare_mkdir(size: int, case: str, seed: int) -> PreparedOperation:
    prepared = build_lookup_case(size, case, seed, False)
    target_path = prepared.metadata["target_path"]
    prepared.action = lambda: prepared.file_system.mkdir(target_path)
    return prepared


def prepare_put_create(size: int, case: str, seed: int) -> PreparedOperation:
    prepared = build_lookup_case(size, case, seed, False)
    target_path = prepared.metadata["target_path"]
    prepared.action = lambda: prepared.file_system.put(target_path, TEXT_VALUE)
    return prepared


def prepare_put_replace(size: int, case: str, seed: int) -> PreparedOperation:
    prepared = build_lookup_case(size, case, seed, True)
    target_path = prepared.metadata["target_path"]
    prepared.action = lambda: prepared.file_system.put(target_path, REPLACEMENT_VALUE)
    return prepared


def prepare_get(size: int, case: str, seed: int) -> PreparedOperation:
    prepared = build_lookup_case(size, case, seed, True)
    target_path = prepared.metadata["target_path"]
    prepared.action = lambda: prepared.file_system.get(target_path)
    return prepared


def prepare_ls(size: int, case: str, seed: int) -> PreparedOperation:
    rng = random.Random(seed)
    file_system = FileSystem()
    require_ok(file_system.mkdir("/target"))

    if case == "best":
        child_count = 1
    elif case == "average":
        child_count = max(1, (size - 2) // 2)
    else:
        child_count = size - 1

    directory_count = child_count // 2
    file_count = child_count - directory_count
    specifications = []
    specifications.extend(("directory", index) for index in range(directory_count))
    specifications.extend(("file", index) for index in range(file_count))
    rng.shuffle(specifications)

    for kind, index in specifications:
        if kind == "directory":
            require_ok(file_system.mkdir(
                child_path("/target", token("a", index))
            ))
        else:
            require_ok(file_system.put(
                child_path("/target", token("b", index)), "ls_value_" + str(index)
            ))

    remaining = size - 1 - child_count
    if remaining > 0:
        require_ok(file_system.mkdir("/spare"))
        add_filler_branch(file_system, "/spare", remaining - 1, rng)

    return PreparedOperation(
        file_system=file_system,
        action=lambda: file_system.ls("/target"),
        metadata={
            "n": size,
            "h": 1,
            "s": max(child_count, BRANCH_FACTOR if remaining > 0 else 1),
            "s_path": 2 if remaining > 0 else 1,
            "L": TOKEN_LENGTH,
            "k": child_count,
            "r": 0,
            "m": 0,
            "output_bytes": 0,
        },
    )


def prepare_rm(size: int, case: str, seed: int) -> PreparedOperation:
    rng = random.Random(seed)
    file_system = FileSystem()

    if case == "best":
        require_ok(file_system.mkdir("/parent"))
        require_ok(file_system.mkdir("/spare"))
        require_ok(file_system.put("/parent/victim", "remove_me"))
        add_filler_branch(file_system, "/spare", size - 3, rng)
        target_path = "/parent/victim"
        removed_count = 1
        maximum_children = BRANCH_FACTOR
        path_children = 2
        command_depth = 2
    elif case == "average":
        removed_count = max(2, size // 2)
        require_ok(file_system.mkdir("/victim"))
        add_flat_files(file_system, "/victim", removed_count - 1, rng)
        require_ok(file_system.mkdir("/spare"))
        add_filler_branch(file_system, "/spare", size - removed_count - 1, rng)
        target_path = "/victim"
        maximum_children = max(removed_count - 1, BRANCH_FACTOR)
        path_children = 1
        command_depth = 1
    else:
        removed_count = size
        require_ok(file_system.mkdir("/victim"))
        add_flat_files(file_system, "/victim", removed_count - 1, rng)
        target_path = "/victim"
        maximum_children = removed_count - 1
        path_children = 1
        command_depth = 1

    return PreparedOperation(
        file_system=file_system,
        action=lambda: file_system.rm(target_path),
        metadata={
            "n": size,
            "h": command_depth,
            "s": maximum_children,
            "s_path": path_children,
            "L": TOKEN_LENGTH,
            "k": 0,
            "r": removed_count,
            "m": 0,
            "output_bytes": 0,
        },
    )


def prepare_mv(size: int, case: str, seed: int) -> PreparedOperation:
    rng = random.Random(seed)
    file_system = FileSystem()

    require_ok(file_system.mkdir("/source"))
    require_ok(file_system.mkdir("/destination"))

    if case == "best":
        require_ok(file_system.mkdir("/spare"))
        require_ok(file_system.put("/source/sourcefile", "move_me"))
        add_filler_branch(file_system, "/spare", size - 4, rng)
        source_path = "/source/sourcefile"
        destination_path = "/destination/movedfile"
        moved_count = 1
        maximum_children = BRANCH_FACTOR
        path_children = 3
    elif case == "average":
        require_ok(file_system.mkdir("/spare"))
        moved_count = max(2, size // 2)
        require_ok(file_system.mkdir("/source/item"))
        add_flat_files(file_system, "/source/item", moved_count - 1, rng)
        add_filler_branch(file_system, "/spare", size - moved_count - 3, rng)
        source_path = "/source/item"
        destination_path = "/destination/moved"
        maximum_children = max(moved_count - 1, BRANCH_FACTOR)
        path_children = 3
    else:
        moved_count = size - 2
        require_ok(file_system.mkdir("/source/item"))
        add_flat_files(file_system, "/source/item", moved_count - 1, rng)
        source_path = "/source/item"
        destination_path = "/destination/moved"
        maximum_children = max(moved_count - 1, 1)
        path_children = 2

    return PreparedOperation(
        file_system=file_system,
        action=lambda: file_system.mv(source_path, destination_path),
        metadata={
            "n": size,
            "h": 2,
            "s": maximum_children,
            "s_path": path_children,
            "L": TOKEN_LENGTH,
            "k": 0,
            "r": moved_count,
            "m": 0,
            "output_bytes": 0,
        },
    )


def prepare_find(size: int, case: str, seed: int) -> PreparedOperation:
    rng = random.Random(seed)
    file_system = FileSystem()

    if case == "best":
        require_ok(file_system.mkdir("/data"))
        add_filler_branch(file_system, "/data", size - 1, rng)
        matches = 0
    else:
        if case == "average":
            matches = max(1, size // 10)
        else:
            matches = (size - 1) // 2

        require_ok(file_system.mkdir("/groups"))
        directory_paths, _ = add_directory_tree(
            file_system, "/groups", matches
        )
        directory_paths = directory_paths[1:]
        rng.shuffle(directory_paths)

        for index, directory_path in enumerate(directory_paths):
            require_ok(file_system.put(
                child_path(directory_path, "hitfile0000"), "match_" + str(index)
            ))

        remaining = size - 1 - 2 * matches
        if remaining > 0:
            require_ok(file_system.mkdir("/spare"))
            add_filler_branch(file_system, "/spare", remaining - 1, rng)

    max_depth = 1
    for node in file_system._walk_resources(file_system.root):
        current = node
        depth = 0
        while current.parent is not None:
            depth += 1
            current = current.parent
        max_depth = max(max_depth, depth)

    return PreparedOperation(
        file_system=file_system,
        action=lambda: file_system.find("hitfile0000"),
        metadata={
            "n": size,
            "h": max_depth,
            "s": BRANCH_FACTOR,
            "s_path": BRANCH_FACTOR,
            "L": TOKEN_LENGTH,
            "k": 0,
            "r": 0,
            "m": matches,
            "output_bytes": 0,
        },
    )


def theoretical_units(operation: str, metadata: dict) -> tuple[float, float]:
    n = metadata["n"]
    h = metadata["h"]
    s = metadata["s"]
    s_path = metadata.get("s_path", s)
    length = metadata["L"]
    k = metadata["k"]
    r = metadata["r"]
    matches = metadata["m"]
    path_logarithm = math.log2(s_path + 2)
    global_logarithm = math.log2(s + 2)
    path_cost = h * length * path_logarithm
    allowed_path_cost = h * length * global_logarithm

    if operation in ("MKDIR", "PUT_CREATE", "PUT_REPLACE", "GET"):
        return path_cost, allowed_path_cost
    if operation == "LS":
        actual = path_cost + k * length
        allowed = allowed_path_cost + k * length * math.log2(k + 2)
        return actual, allowed
    if operation == "RM":
        return path_cost + r * length, allowed_path_cost + r * length
    if operation == "MV":
        actual = (h + 2) * length * path_logarithm
        allowed = allowed_path_cost + r * length
        return actual, allowed
    if operation == "FIND":
        result_cost = matches * h * length
        sorting_cost = matches * math.log2(matches + 2) * h * length
        value = n + result_cost + sorting_cost
        return value, value
    raise ValueError(operation)


def operation_preparers() -> dict[str, Callable]:
    return {
        "MKDIR": prepare_mkdir,
        "PUT_CREATE": prepare_put_create,
        "PUT_REPLACE": prepare_put_replace,
        "GET": prepare_get,
        "LS": prepare_ls,
        "RM": prepare_rm,
        "MV": prepare_mv,
        "FIND": prepare_find,
    }


def expected_result(operation: str, result: str) -> None:
    if operation in ("MKDIR", "PUT_CREATE", "PUT_REPLACE", "RM", "MV"):
        if result != "OK":
            raise AssertionError(operation + ": ожидался OK, получен " + repr(result))
    elif operation == "GET":
        if not result.startswith("VALUE "):
            raise AssertionError("GET: неожиданный результат " + repr(result))
    elif operation in ("LS", "FIND"):
        if not result.startswith("ITEMS "):
            raise AssertionError(operation + ": неожиданный результат " + repr(result))


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def measure_time_case(operation: str, case: str, size: int, seed: int,
                      preparer: Callable) -> tuple[dict, list[dict]]:
    measurements = []
    last_metadata = None

    for repetition in range(1, REPEATS + 1):
        prepared = preparer(size, case, seed)
        last_metadata = prepared.metadata
        gc.collect()
        start = time.perf_counter()
        result = prepared.action()
        elapsed_ms = (time.perf_counter() - start) * 1000
        expected_result(operation, result)
        prepared.metadata["output_bytes"] = len(result.encode("utf-8"))
        measurements.append(elapsed_ms)

        if operation == "PUT_CREATE":
            if prepared.file_system.get(prepared.metadata["target_path"]) != "VALUE " + TEXT_VALUE:
                raise AssertionError("PUT_CREATE: содержимое созданного файла неверно")
        elif operation == "PUT_REPLACE":
            if prepared.file_system.get(prepared.metadata["target_path"]) != "VALUE " + REPLACEMENT_VALUE:
                raise AssertionError("PUT_REPLACE: содержимое файла не заменено")

        del prepared

    p25 = percentile(measurements, 0.25)
    p75 = percentile(measurements, 0.75)
    theory, allowed = theoretical_units(operation, last_metadata)
    summary = {
        "operation": operation,
        "case": case,
        "case_name": CASE_NAMES[case],
        **last_metadata,
        "seed": seed,
        "repeats": REPEATS,
        "median_ms": statistics.median(measurements),
        "min_ms": min(measurements),
        "max_ms": max(measurements),
        "p25_ms": p25,
        "p75_ms": p75,
        "iqr_ms": p75 - p25,
        "stdev_ms": statistics.stdev(measurements) if len(measurements) > 1 else 0.0,
        "theory_units": theory,
        "spec_bound_units": allowed,
    }
    raw_rows = [
        {
            "operation": operation,
            "case": case,
            "n": size,
            "seed": seed,
            "repeat": index,
            "elapsed_ms": value,
        }
        for index, value in enumerate(measurements, 1)
    ]
    return summary, raw_rows


def collect_nodes(file_system: FileSystem) -> list:
    return [file_system.root] + list(file_system._walk_resources(file_system.root))


def memory_breakdown(file_system: FileSystem) -> dict:
    nodes = collect_nodes(file_system)
    directories = [node for node in nodes if node.is_directory]
    files = [node for node in nodes if not node.is_directory]

    node_bytes = sum(
        node.__sizeof__() + node.__dict__.__sizeof__()
        for node in nodes
    )
    tree_bytes = sum(
        node.children_tree.__sizeof__()
        + node.children_tree.__dict__.__sizeof__()
        for node in directories
    )

    names = {}
    contents = {}
    for node in nodes:
        names[id(node.name)] = node.name
        if node.content is not None:
            contents[id(node.content)] = node.content

    name_bytes = sum(value.__sizeof__() for value in names.values())
    content_bytes = sum(value.__sizeof__() for value in contents.values())
    file_system_bytes = (
        file_system.__sizeof__() + file_system.__dict__.__sizeof__()
    )

    return {
        "objects_excluding_root": len(nodes) - 1,
        "objects_including_root": len(nodes),
        "directories_including_root": len(directories),
        "files": len(files),
        "avl_trees": len(directories),
        "avl_nodes_including_root": len(nodes),
        "filesystem_shallow_bytes": file_system_bytes,
        "avl_node_bytes": node_bytes,
        "avl_tree_bytes": tree_bytes,
        "name_string_bytes": name_bytes,
        "content_string_bytes": content_bytes,
        "components_total_bytes": (
            file_system_bytes + node_bytes + tree_bytes + name_bytes + content_bytes
        ),
    }


def build_memory_case(size: int, shape: str, seed: int) -> FileSystem:
    rng = random.Random(seed)
    file_system = FileSystem()

    if shape == "file_rich":
        require_ok(file_system.mkdir("/data"))
        add_flat_files(file_system, "/data", size - 1, rng)
        return file_system

    if shape == "directory_rich":
        require_ok(file_system.mkdir("/directories"))
        add_directory_tree(file_system, "/directories", size - 1)
        return file_system

    if shape == "average":
        prepared = build_lookup_case(size, "average", seed, True)
        return prepared.file_system

    raise ValueError(shape)


def measure_retained_memory(size: int, shape: str, seed: int) -> dict:
    samples = []

    for _ in range(MEMORY_REPEATS):
        gc.collect()
        tracemalloc.start()
        file_system = build_memory_case(size, shape, seed)
        gc.collect()
        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
        breakdown = memory_breakdown(file_system)
        tracemalloc.stop()
        samples.append({
            "tracemalloc_current_bytes": current_bytes,
            "tracemalloc_peak_bytes": peak_bytes,
            "tracemalloc_peak_extra_bytes": max(0, peak_bytes - current_bytes),
            **breakdown,
        })
        del file_system

    keys = list(samples[0].keys())
    summary = {
        "n": size,
        "shape": shape,
        "seed": seed,
        "repeats": MEMORY_REPEATS,
    }

    for key in keys:
        values = [sample[key] for sample in samples]
        summary[key] = statistics.median(values)
        if key == "tracemalloc_current_bytes":
            p25 = percentile(values, 0.25)
            p75 = percentile(values, 0.75)
            summary["current_memory_iqr_bytes"] = p75 - p25
            summary["current_memory_min_bytes"] = min(values)
            summary["current_memory_max_bytes"] = max(values)

    return summary


def measure_operation_memory(operation: str, case: str, size: int,
                             seed: int, preparer: Callable) -> dict:
    peak_extras = []
    current_deltas = []
    last_metadata = None

    for _ in range(MEMORY_REPEATS):
        tracemalloc.start()
        prepared = preparer(size, case, seed)
        last_metadata = prepared.metadata
        baseline, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        result = prepared.action()
        current, peak = tracemalloc.get_traced_memory()
        peak_extras.append(max(0, peak - baseline))
        current_deltas.append(current - baseline)
        expected_result(operation, result)
        del result
        del prepared
        tracemalloc.stop()

    return {
        "operation": operation,
        "case": case,
        "case_name": CASE_NAMES[case],
        "n": size,
        "seed": seed,
        "repeats": MEMORY_REPEATS,
        "h": last_metadata["h"],
        "s": last_metadata["s"],
        "s_path": last_metadata.get("s_path", last_metadata["s"]),
        "L": last_metadata["L"],
        "r": last_metadata["r"],
        "m": last_metadata["m"],
        "median_peak_extra_bytes": statistics.median(peak_extras),
        "min_peak_extra_bytes": min(peak_extras),
        "max_peak_extra_bytes": max(peak_extras),
        "median_current_delta_bytes": statistics.median(current_deltas),
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_environment() -> None:
    lines = [
        "Python: " + platform.python_version() + " (" + platform.python_implementation() + ")",
        "Platform: " + platform.platform(),
        "Processor: " + (platform.processor() or "не определён"),
        "CPU count: " + str(os.cpu_count()),
        "Seed: " + str(SEED),
        "Sizes: " + ", ".join(str(value) for value in SIZES),
        "Time repeats: " + str(REPEATS),
        "Memory repeats: " + str(MEMORY_REPEATS),
        "Branch factor for auxiliary trees: " + str(BRANCH_FACTOR),
        "Component length: " + str(TOKEN_LENGTH),
        "Timing: operation method only; data generation is outside timed interval",
    ]
    (OUTPUT_DIR / "environment.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_methodology() -> None:
    lines = [
        "Методика исследования производительности и памяти файловой системы",
        "",
        "Размер n — число объектов до операции без корневого каталога. Корень существует всегда и добавляет O(1) к размеру.",
        "Все пути и имена состоят из токенов длиной до 12 символов; максимальная глубина пути в тесте равна 64 компонентам.",
        "Генерация структуры, создание путей и подготовка аргументов выполняются вне измеряемого интервала. Время измеряется только вокруг вызова метода FileSystem.",
        "Для каждой комбинации операции, случая и размера выполняется пять независимых подготовок и измерений. В отчёт записываются медиана, минимум, максимум, Q1, Q3, IQR и стандартное отклонение.",
        "Случайные порядки вставки задаются seed, который записан в CSV для каждой серии.",
        "",
        "Характерные случаи:",
        "best — короткий путь, небольшое число детей на проверяемом пути, малый удаляемый/перемещаемый объект или отсутствие совпадений FIND.",
        "average — путь глубиной 8, умеренная ветвистость, поддерево около половины размера либо около 10 процентов совпадений FIND.",
        "worst — путь глубиной 64 для путевых команд, большая ветвистость LS/RM, поддерево почти всего хранилища для MV либо максимальное число совпадений FIND в построенном сценарии.",
        "Эти случаи являются явно заданными характерными моделями, а не утверждением о вероятностном среднем для всех возможных входов.",
        "",
        "Обозначения: h — число компонентов обрабатываемого пути; s — максимальное число непосредственных детей любого каталога в хранилище; s_path — максимум числа детей только в каталогах, через которые проходит операция; L — максимальная длина имени; k — число непосредственных детей LS; r — число удаляемых или перемещаемых объектов; m — число совпадений FIND.",
        "В time_summary.csv theory_units — теоретическая зависимость для фактической реализации с использованием s_path там, где операция проходит только по отдельному пути. spec_bound_units — соответствующая верхняя оценка с глобальным s и допущениями условия.",
        "Для MKDIR, PUT и GET используется h*L*log2(s_path+2). Для LS — стоимость прохода по пути плюс k*L на обход и формирование вывода. Для RM — стоимость прохода по пути плюс r*L на освобождение поддерева.",
        "Для MV фактическая реализация меняет родителя и имя перемещаемого корневого узла, сохраняя всё его поддерево без обхода потомков; поэтому фактическая оценка не содержит r. В spec_bound_units дополнительно указана разрешённая условием оценка с r*L.",
        "Для FIND используется полный обход n объектов, построение m полных путей и сортировка результатов: O(n + m*h*L + m*log(m+2)*h*L).",
        "Теоретические кривые на PNG-графиках нормируются на первую измеренную точку соответствующей серии. Они сравнивают форму зависимости и не являются абсолютными прогнозами времени.",
        "",
        "Память:",
        "memory_summary.csv сравнивает файловое хранилище с преобладанием файлов, смешанную структуру и структуру с большим числом каталогов.",
        "tracemalloc_current_bytes оценивает объём отслеживаемых Python-аллокаций живого хранилища. Разбивка __sizeof__ учитывает неглубокие размеры FileSystem, AvlNode, AvlTree и строк; она не включает полностью все объекты, на которые они ссылаются, и служит приближённой оценкой.",
        "operation_memory.csv фиксирует дополнительный пиковый объём памяти во время FIND, RM и MV. Для FIND пик включает временные массивы путей и буфер сортировки; для RM и MV — временные данные самого вызова.",
        "",
        "Графики и CSV используют ту же реализацию FileSystem, что и основное приложение. Ввод/вывод CLI, печать результатов и генерация тестовых данных в измерение времени не входят.",
    ]
    (OUTPUT_DIR / "methodology.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def create_graphs(time_rows: list[dict], memory_rows: list[dict],
                  operation_memory_rows: list[dict]) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib не установлен: CSV сохранены, графики не построены.")
        print("Для графиков выполните: python3 -m pip install matplotlib")
        return

    operations = list(operation_preparers())

    for operation in operations:
        plt.figure(figsize=(10, 6))
        for case in ("best", "average", "worst"):
            selected = sorted(
                [row for row in time_rows
                 if row["operation"] == operation and row["case"] == case],
                key=lambda row: row["n"],
            )
            if not selected:
                continue
            sizes = [row["n"] for row in selected]
            measured = [row["median_ms"] for row in selected]
            theoretical = [row["theory_units"] for row in selected]
            scale = measured[0] / theoretical[0] if theoretical[0] else 0
            normalized_theory = [value * scale for value in theoretical]
            plt.plot(sizes, measured, marker="o", label=case + ": измерено")
            plt.plot(
                sizes, normalized_theory, linestyle="--",
                label=case + ": теория, нормированная",
            )

        plt.title(operation + " — время выполнения")
        plt.xlabel("Число объектов до операции")
        plt.ylabel("Медианное время, мс")
        plt.grid(True)
        plt.legend(fontsize=8)
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / ("time_" + operation.lower() + ".png"), dpi=150)
        plt.close()

    if memory_rows:
        plt.figure(figsize=(10, 6))
        for shape in ("file_rich", "average", "directory_rich"):
            selected = sorted(
                [row for row in memory_rows if row["shape"] == shape],
                key=lambda row: row["n"],
            )
            if selected:
                plt.plot(
                    [row["n"] for row in selected],
                    [row["tracemalloc_current_bytes"] for row in selected],
                    marker="o", label=shape,
                )
        plt.title("Использование памяти при разном составе хранилища")
        plt.xlabel("Число объектов")
        plt.ylabel("Память по tracemalloc, байт")
        plt.grid(True)
        plt.legend()
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / "memory_filesystem.png", dpi=150)
        plt.close()

        for shape in ("file_rich", "average", "directory_rich"):
            selected = sorted(
                [row for row in memory_rows if row["shape"] == shape],
                key=lambda row: row["n"],
            )
            if not selected:
                continue
            sizes = [row["n"] for row in selected]
            plt.figure(figsize=(10, 6))
            plt.plot(sizes, [row["avl_node_bytes"] for row in selected],
                     marker="o", label="AvlNode и словари атрибутов")
            plt.plot(sizes, [row["avl_tree_bytes"] for row in selected],
                     marker="o", label="AvlTree и словари атрибутов")
            plt.plot(sizes, [
                row["name_string_bytes"] + row["content_string_bytes"]
                for row in selected
            ], marker="o", label="Строки имён и содержимого")
            plt.plot(sizes, [row["filesystem_shallow_bytes"] for row in selected],
                     marker="o", label="FileSystem")
            plt.title("Состав памяти: " + shape)
            plt.xlabel("Число объектов")
            plt.ylabel("Оценка размеров компонентов, байт")
            plt.grid(True)
            plt.legend(fontsize=8)
            plt.tight_layout()
            plt.savefig(OUTPUT_DIR / ("memory_components_" + shape + ".png"), dpi=150)
            plt.close()

    if operation_memory_rows:
        plt.figure(figsize=(10, 6))
        for operation in ("FIND", "RM", "MV"):
            selected = sorted(
                [row for row in operation_memory_rows
                 if row["operation"] == operation and row["case"] == "worst"],
                key=lambda row: row["n"],
            )
            if selected:
                plt.plot(
                    [row["n"] for row in selected],
                    [row["median_peak_extra_bytes"] for row in selected],
                    marker="o", label=operation,
                )
        plt.title("Дополнительная пиковая память операций FIND, RM и MV")
        plt.xlabel("Число объектов")
        plt.ylabel("Дополнительная память, байт")
        plt.grid(True)
        plt.legend()
        plt.tight_layout()
        plt.savefig(OUTPUT_DIR / "operation_peak_memory.png", dpi=150)
        plt.close()


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_environment()
    write_methodology()

    time_summary_rows = []
    time_repeat_rows = []
    preparers = operation_preparers()

    total_cases = len(preparers) * len(SIZES) * len(CASE_NAMES)
    completed = 0

    for operation, preparer in preparers.items():
        for case_index, case in enumerate(CASE_NAMES):
            for size_index, size in enumerate(SIZES):
                seed = SEED + len(time_summary_rows) * 1_009 + size_index * 97 + case_index
                summary, raw_rows = measure_time_case(
                    operation, case, size, seed, preparer
                )
                time_summary_rows.append(summary)
                time_repeat_rows.extend(raw_rows)
                completed += 1
                print(
                    f"[{completed}/{total_cases}] {operation}: {case}, "
                    f"n={size}, median={summary['median_ms']:.6f} ms"
                )

    memory_rows = []
    memory_shapes = ("file_rich", "average", "directory_rich")
    for shape_index, shape in enumerate(memory_shapes):
        for size_index, size in enumerate(SIZES):
            seed = SEED + 700_001 + shape_index * 10_000 + size_index
            memory_rows.append(measure_retained_memory(size, shape, seed))
            print(f"Память файловой системы: {shape}, n={size}")

    operation_memory_rows = []
    for operation in ("FIND", "RM", "MV"):
        preparer = preparers[operation]
        for case_index, case in enumerate(CASE_NAMES):
            for size_index, size in enumerate(SIZES):
                seed = SEED + 900_001 + len(operation) * 10_000 + case_index * 1_009 + size_index
                operation_memory_rows.append(
                    measure_operation_memory(operation, case, size, seed, preparer)
                )
                print(f"Пиковая память {operation}: {case}, n={size}")

    write_csv(OUTPUT_DIR / "time_summary.csv", time_summary_rows)
    write_csv(OUTPUT_DIR / "time_repeats.csv", time_repeat_rows)
    write_csv(OUTPUT_DIR / "memory_summary.csv", memory_rows)
    write_csv(OUTPUT_DIR / "operation_memory.csv", operation_memory_rows)
    create_graphs(time_summary_rows, memory_rows, operation_memory_rows)

    print("\nИсследование завершено.")
    print("Результаты:", OUTPUT_DIR)
    print("Файлы:")
    print("  time_summary.csv")
    print("  time_repeats.csv")
    print("  memory_summary.csv")
    print("  operation_memory.csv")
    print("  environment.txt")
    print("  methodology.txt")
    print("  time_*.png, memory_filesystem.png, memory_components_*.png, operation_peak_memory.png")


if __name__ == "__main__":
    main()