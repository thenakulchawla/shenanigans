# Shenanigans — Claude context

## Bazel setup

This repo is built with Bazel. The root `MODULE.bazel` is the single bzlmod workspace for all projects (Go, Python, C/C++).

Key files:
- `MODULE.bazel` — bzlmod root; declares rules (`rules_go`, `gazelle`, `rules_python`, `rules_cc`), the Go SDK and Python toolchain versions, Go deps (from the root `go.mod`), pip deps, and Boost
- `.bazelversion` — pins Bazel version for Bazelisk
- `BUILD.bazel` (root) — the `gazelle` runner (Go + Python plugin) and the Python module-mapping/manifest targets
- `.bazelrc` — workspace-level Bazel flags
- `requirements.in` / `requirements_lock.txt` — third-party Python deps for every Bazel-built Python project
- `gazelle_python.yaml` — generated map from Python import names to pip packages (used by Gazelle)

### Dependency management

- All Go code is one module, `github.com/thenakulchawla/shenanigans` (root `go.mod`, no `go.work`). When importing a repo that was its own module: delete its `go.mod`/`go.sum`/`vendor/`, rewrite its internal imports to `github.com/thenakulchawla/shenanigans/<dir>/...`, then `go mod tidy` (pin versions back with `go get pkg@vX` if tidy upgrades them)
- Bazel reads Go deps via `go_deps.from_file(go_mod = "//:go.mod")`. After changing `go.mod`, run `bazel mod tidy` to update the `use_repo(go_deps, ...)` list in `MODULE.bazel`
- Python deps: add the package to `requirements.in`, then:
  ```
  uv pip compile requirements.in --python-version 3.11 --generate-hashes -o requirements_lock.txt
  bazel run //:gazelle_python_manifest.update
  bazel run //:gazelle
  ```
  `//:gazelle_python_manifest.test` fails if `gazelle_python.yaml` is stale.
- C++ deps come from the Bazel Central Registry (e.g. `@boost.geometry`), declared with `bazel_dep` in `MODULE.bazel`
- The `bazel-*` symlinks at the repo root are Bazel output symlinks, not source files (in `.gitignore`)

### Gazelle

Gazelle auto-generates `BUILD.bazel` files for Go and Python. Run after adding/moving Go or Python files:

```
bazel run //:gazelle
```

The directories it processes are listed in the `args` of the root `gazelle` target — add new Go/Python projects there.

Go: the root `# gazelle:prefix github.com/thenakulchawla/shenanigans` covers every Go directory; don't add per-directory prefixes. Gazelle names a `go_binary` after its directory (e.g. `cmd`) — renaming it is fine, Gazelle keeps the new name.

Python:
- Each project directory has `# gazelle:python_root` in its `BUILD.bazel`, so imports resolve from that directory (e.g. `from database.db import ...` in `stellar-assignment`).
- `python-dsa` is flat: every script lives directly in `python-dsa/`, and its category goes in a comment frontmatter block at the top of the file (`# ---` / `# category: arrays` / `# ---`). Don't add subdirectories; don't name a file after a stdlib module (that's why the queue is `linked_queue.py`), since the directory is on `sys.path`.
- Scripts import each other by bare name (`from node import Node`). Gazelle omits `imports` when a package is its own Python root, so the `python-dsa` library carries `imports = ["."],  # keep` — every binary depends on it and inherits the path.
- Files with `if __name__ == "__main__"` become `py_binary` targets; `test_*.py` become `py_test`.
- A directory that is its own `python_root` must be listed directly in the root `gazelle` args (e.g. `mwdb/phase1`, not `mwdb`) — otherwise Gazelle generates nothing for it.
- Scripts that read data files get them via `data = [...]  # keep` and locate them relative to `__file__`, not the working directory (`bazel run` runs in the runfiles tree). See `mwdb/phase1/common.py`.

C/C++ BUILD files are hand-written (`rules_cc`); Gazelle does not touch them.

### Projects

| Directory | Language | Bazel targets |
|---|---|---|
| `parse-git` | Go | `//parse-git:parse-git` (binary), `//parse-git/...` |
| `go-dsa` | Go | `//go-dsa/...` |
| `go-fundamentals` | Go | `//go-fundamentals/cmd:learn-go` (binary; subcommands `defer`, `err-grp`, `wait-grp`, `channels`) |
| `workbench` | Go | `//workbench/...` |
| `parchment` | Go (library) | `//parchment` (contextual zerolog logger, used by `go-fundamentals` and `go-dsa/random`), `//parchment:parchment_test` |
| `structiverse` | Go (library) | `//structiverse/stack`, `//structiverse/stack:stack_test` |
| `python-dsa` | Python | `//python-dsa:<script>` (one `py_binary` per script, e.g. `:trie`) |
| `stellar-assignment` | Python | `//stellar-assignment:run` (needs `ENV_FILE_LOCATION` and MongoDB) |
| `mwdb/phase1` | Python | `//mwdb/phase1:print_actor_vector`, `:print_genre_vector`, `:print_user_vector`, `:differentiate_genre` (args as in its README.txt) |
| `mwdb/phase2` | Python | `//mwdb/phase2:3b`, `:q1partb`, `:q1partc`, `:q2parta`, `:q2partc` (reads phase1's dataset) |
| `mwdb/phase3` | Python | `//mwdb/phase3:task1a` … `:task1e`, `:lsh`, `:svm`, `:Task5Knn`, `:Task5DecisionTree` (+ `_v1` variants). `phase3_dataset/` is synthetic, made by `generate_dataset.py` (seeded; rerun it after changing it, e.g. `bazel run //mwdb/phase3:generate_dataset`). Pass input-file args as absolute paths, since `bazel run` runs in the runfiles tree |
| `lamport-clocks` | Python | `//lamport-clocks:red_envelope_algo` |
| `clean` | Python | `//clean:macos` (`clean/clean/` is a checked-in venv, excluded) |
| `test_programs` | Python, C++ | `//test_programs:endianness`, `:min_heap`, `:palindrome` |
| `tcp` | C | `//tcp:tcp-server`, `//tcp:tcp-client` |
| `In-Memory-Spatial-DB` | C++ | `//In-Memory-Spatial-DB:spatial-db` (query engine), `:spatial-index-point-test`, `:spatial-index-rect-test`, `:integration-test`, `:benchmarking` |

The spatial DB "test" programs only print results and always exit 0, so they are `cc_binary`, not `cc_test`. `:integration-test` reads `sampleQueries.txt` from the current directory, so run it from `In-Memory-Spatial-DB/src/integration`.

Not in Bazel: `micrograd` and `learnml` (need `torch`), `advances-quadtree` (C++/Java, CMake), and the LaTeX dirs `thesis` and `advanceMemorySystems`.


### Versions

- Bazel: 7.7.3 (see `.bazelversion`) — Boost 1.92 and rules_go 0.65 need ≥ 7.6/7.7
- rules_go: 0.65.0 (0.61.1 broke cgo builds of the Python Gazelle plugin's tree-sitter dep on macOS)
- gazelle: 0.51.3
- rules_python / rules_python_gazelle_plugin: 1.9.3 (2.x requires Bazel 8+)
- rules_cc: 0.2.29
- Boost (geometry, foreach, config): 1.92.0
- Go SDK: 1.27.1, Python: 3.11 (both downloaded by Bazel, not the system install)
