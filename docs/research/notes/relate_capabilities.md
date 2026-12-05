# Relate (Neo4j's embedded Cypher graph database): verified capability sheet for ColdGuard

Researched Dec 3 2026. Every URL below was opened. Pages were read through a fetch tool that paraphrases long pages, so exact error strings and flag spellings should be checked once against the live docs or `relate --help` on Day 1. "Unverified" marks claims not confirmed on an opened page.

Main sources:
- Repo README: https://raw.githubusercontent.com/relatedb/relate/main/README.md
- Docs index: https://relatedb.ai/docs/ (full index at https://relatedb.ai/docs/llms.txt, not opened)

---

## 1. Versions, release notes, platforms, install methods

### Takeaway
The latest published release is **1.5.0 (Dec 1 2026)**. Eight releases have shipped since the 1.0.0 launch on Nov 11 2026, so the project moves fast and breaking changes happen. Windows x86-64 is supported for the CLI and the Python wheel. On Windows, `relate upgrade` cannot replace the running exe and tells you to rerun the installer. Extensions appear to be macOS and Linux only.

### Cited findings
- Announced Nov 11 2026 at NODES 2026 as "an open-source, embedded graph database". It is a new Rust implementation with bindings for Python, JavaScript, Rust, Java, Go and Swift, plus a WebAssembly build. — [Neo4j blog](https://neo4j.com/blog/agentic-ai/meet-relate-by-neo4j-an-embedded-database-for-ai-agents/)
- PyPI `relate-db` versions: 1.0.0 (Nov 11), 1.0.1 (Nov 12), 1.0.2 (Nov 16), 1.1.0 (Nov 17), 1.2.0 (Nov 20), 1.3.0 (Nov 25), 1.4.0 (Nov 27), 1.5.0 (Dec 1 2026). Requires Python >=3.9, with classifiers for 3.9 to 3.12. Each platform gets one abi3 wheel. — [PyPI relate-db](https://pypi.org/project/relate-db/)
- 1.5.0 wheels exist for Windows x86-64, Linux glibc 2.17+ (x86-64 and aarch64) and macOS (arm64 and x86-64), plus an sdist. There is **no Windows arm64 wheel**. The license is Apache-2.0. — [PyPI relate-db](https://pypi.org/project/relate-db/)
- PyPI flags 1.5.0 with a "Change of provenance": the publishing workflow moved from `publish-registries.yml` to `release.yml`. The files carry GitHub Actions attestations from github.com/relatedb/relate. — [PyPI relate-db](https://pypi.org/project/relate-db/)
- GitHub release highlights (the page was truncated, so notes may be incomplete) — [GitHub releases](https://github.com/relatedb/relate/releases):
  - 1.5.0: fast CSV/Parquet import, per-store config, read-only session enforcement, and new `.relate.lock` / `.relate.writer` markers.
  - 1.4.0: statement timeouts, plus `statement_timeout` on Python connections.
  - 1.3.0: full-pattern `SEARCH`, and winget/Chocolatey/Scoop packages.
  - 1.2.0: sidecar directory renamed from `.cypherlite/` to `.relate/`.
- **Version conflict:** the limitations doc says "Relate 1.5.1", and the README's Java example pins `ai.relatedb:relate:1.5.1`. The releases page and PyPI both show 1.5.0 as latest. Most likely the docs on `main` run ahead of the published release. — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md); [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md); [PyPI](https://pypi.org/project/relate-db/)
- Install methods — [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md):
  - macOS/Linux: `curl -sSfL https://relatedb.ai/install.sh | bash`
  - Windows: `irm https://relatedb.ai/install.ps1 | iex`, which installs `relate.exe` under `%LOCALAPPDATA%\Programs\relate`
  - `brew install relatedb/tap/relate`
  - `pip install relate-db`, imported as `relate`
  - npm `@relate/relate` (Node 18+) and `@relate/relate-wasm` (browser)
  - Maven `ai.relatedb:relate` (Java 17+)
  - Cargo via git
  - `relate-windows-amd64.exe` from the releases page
  - Docker via `make docker`
- Windows caveats — [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md):
  - The installer supports PowerShell 5.1 and 7. The C runtime is statically linked, so no VC++ redistributable is needed.
  - "A running `.exe` can't replace itself", so `relate upgrade` on Windows tells you to rerun the PowerShell installer.
  - Scripted install and self-update cover macOS/Linux on amd64 and arm64.
- `relate upgrade --check` reports current and latest versions without installing. `GITHUB_TOKEN` is optional for downloads. — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- Extensions (`relate run <name>`, `relate extension install <name>`):
  - The first-party channel scope is `darwin`/`linux` on `amd64`/`arm64`.
  - The wire tests are "unix-gated", and the `check` verb requires the exec bit.
  - The spec never says outright that Windows is unsupported.
  — [extensions spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/extensions/spec.md)

### Inferences
- The claim "extensions are macOS/Linux only" is **effectively confirmed**: the channel only publishes darwin/linux builds. ColdGuard does not need extensions.
- The claim "`relate upgrade` doesn't work on Windows" is **confirmed in effect**: it prints a "rerun the installer" message rather than upgrading.
- Pin `relate-db==1.5.0` exactly in `requirements.txt`. Releases land every few days and change the store format (see §8).

### Gaps
- No standalone CHANGELOG file was opened; only the GitHub releases page was read, and it was truncated.
- The Windows CLI binary is assumed to have feature parity with Linux. I found no statement either way.

---

## 2. Python API

### Takeaway
The package is `relate-db` and you `import relate`. It has a sqlite3/DB-API-style API:
- `relate.connect(path, read_only=True)` opens a store read-only.
- `conn.autocommit = False` plus `conn.commit()` / `conn.rollback()` give explicit transactions. Closing a connection rolls back any open transaction.
- Parameters are a `dict` referenced as `$name`.
- Exceptions follow the DB-API hierarchy under `relate.Error`.

### Cited findings
- **Opening a store.** `relate.connect(database=":memory:", namespace="neo4j", read_only=..., preview=...)`. The same options exist on `relate.Database(uri, ...)` and `relate.Connection(...)`. — [Python spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md)
  - `read_only=True` "loads the store once and refuses writes and checkpoints". A missing store is an error.
  - The default is writable, and a missing store is created at open.
  - A writable open of a `.rl` bundle imports a `relate.yaml` that sits beside it.
- `--database` / store path accepts a directory, a `.rl` file (legacy `.cl` files still open) or `:memory:`. It is never a URL. — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **Transactions.** — [PyPI description](https://pypi.org/project/relate-db/); [Python spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md)
  - PyPI describes the API as "sqlite3-style, DB-API 2.0 flavoured", with execute/executemany, cursors, commit/rollback and a context manager.
  - Autocommit is on by default.
  - `conn.autocommit = False` makes the first statement open a transaction.
  - `commit()` returns a bookmark `"relate:<n>"`, or `None` if nothing was committed.
  - The PyPI error-handling example calls `conn.rollback()`. Closing a connection rolls back an open transaction.
  - The native class has `Database.commit_transaction()`.
- Transactions are **single-level**: there are no nested transactions or savepoints. — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)
- **Constraints inside a transaction.** — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)
  - Constraints are checked per statement.
  - `unique` and `key` are also checked at commit.
  - Write-skew is not detected in general.
- **Execution and parameters.** — [Python spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md)
  - Methods: `Database.execute(query, params)`, `execute_arrow(...)` (Arrow IPC bytes), `classify(query, params)` (plans without running), and `Cursor.execute` / `executemany`.
  - Parameters must be a `dict` with string keys referenced as `$name`. A non-dict or a missing parameter raises `ProgrammingError` before execution.
- **Python to Cypher type mapping.** — [Python spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md)
  - `None`, `bool`, `int` (64-bit, otherwise `DataError`), `float` and `str` map to their Cypher equivalents.
  - `datetime`, `date`, `time` and `timedelta` map to temporal types.
  - `relate.Duration`, `relate.Vector`, `relate.Point` and `uuid.UUID` map to their Cypher kinds.
  - `bytes` becomes `LIST<INTEGER>`, `list`/`tuple` become `LIST`, and `dict` becomes `MAP`.
- **Results.** — [Python spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md)
  - Rows are `relate.Record`, a dict subclass.
  - Cursor methods: `fetchone/fetchmany/fetchall`, `single()`, `data()`, `to_df()`, `to_arrow()`, `graph()` and `consume()` (which returns a `ResultSummary` with counters and the bookmark).
  - Nodes, relationships and paths have `.to_dict()`.
  - `DATETIME` comes back as an aware `datetime`. `DURATION` comes back as `relate.Duration`.
- **Errors.** — [Python spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md)
  - Classes: `relate.Error`, with subclasses `ProgrammingError`, `DataError`, `OperationalError`, `NotSupportedError` and `ResultNotSingleError`.
  - Each error has the attributes `kind`, `tck_class`, `neo4j_code`, `gql_status`, `stage` and `retryable`.
  - `OperationalError` covers `DatabaseNotFound`, `WriteOnReadOnlyAccessDatabase`, `TransactionError`, a poisoned or fenced store, and statement timeout.
  - `DataError` covers the capacity family (`MemoryLimitExceeded`).
- **Threading.** — [Python spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md)
  - `relate.threadsafety == 1`, and a `Connection` is **thread-affine**. Using it from another thread raises `ProgrammingError` with kind `WrongThread`.
  - The GIL is released around execute, connect, flush and close.
  - "A second writable open of a file store is refused by the writer lease."
- `statement_timeout` on Python connections was added in 1.4.0. — [GitHub releases](https://github.com/relatedb/relate/releases)
- **CLI exit codes.** — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/); [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md)

  | Code | Meaning |
  |---|---|
  | 0 | Success, including a capped result |
  | 1 | General, storage or capacity error, or invalid config |
  | 2 | Usage error |
  | 5 | Conflict, or a locked store |
  | 6 | Rejected statement: syntax, semantic or type error, a write on a read-only store, a safe-mode violation, or traversal depth exceeded |
  | 7 | Query timeout (`code: "timeout"`) |

- The repo's `examples/python/python_demo.py` docstring still says the package "is not yet published to PyPI", which contradicts PyPI. The docstring is stale. — [python_demo.py](https://raw.githubusercontent.com/relatedb/relate/main/examples/python/python_demo.py); [PyPI](https://pypi.org/project/relate-db/)

### Inferences
- The dry-run pattern should work: set `autocommit=False`, run the change, query the consequences on the same connection, then call `rollback()`. Whether a query inside the open transaction sees that transaction's own uncommitted writes is not stated anywhere I read. It is standard behaviour, but it must be tested on Day 1.
- Because connections are thread-affine, ColdGuard's gateway, watchdog and MCP server need one connection per thread, or a single DB-owner thread behind a queue.

### Gaps
- I did not see the exact signature of `rollback()` or the context-manager semantics (does `with conn:` commit on success and roll back on exception?). PyPI mentions a context manager but did not show its behaviour.
- Whether a Python `connect()` takes a timeout or memory-limit keyword (other than `statement_timeout`) was not confirmed.

---

## 3. Cypher coverage

### Takeaway
Relate covers what ColdGuard needs: quantified path patterns, `SHORTEST k` / `ALL SHORTEST` / `ANY`, variable-length paths, all CALL subquery forms, unique/key/existence/type constraints, range/text/point/full-text/vector indexes, and full temporal, list and map functions. The main gaps compared with Neo4j are: no APOC or GDS, only one graph per store, no users or roles, only `CYPHER 25`, and a default 500-hop bound.

### Cited findings
- **Variable-length paths:** `*`, `*n`, `*n..m`, `*n..`, `*..m`. — [patterns.md](https://relatedb.ai/docs/reference/cypher/patterns.md)
- **Quantified path patterns:** `((a)-[r:KNOWS]->(b)){1,3}` and `-[:KNOWS]->{1,3}`, with quantifiers `{n}`, `{n,m}`, `{n,}`, `{,m}`, `+` and `*`. — [patterns.md](https://relatedb.ai/docs/reference/cypher/patterns.md)
- **Path selectors:** `ANY SHORTEST`, `ALL SHORTEST`, `SHORTEST k`, `SHORTEST k GROUPS`, `ANY`, `ANY k`. — [patterns.md](https://relatedb.ai/docs/reference/cypher/patterns.md)
- **Other path features.** — [patterns.md](https://relatedb.ai/docs/reference/cypher/patterns.md)
  - Path functions: `shortestPath()` and `allShortestPaths()`.
  - Path modes: `WALK`, `TRAIL`, `ACYCLIC`.
  - Inline `WHERE` inside node and relationship patterns.
- **Path limits.** — [patterns.md](https://relatedb.ai/docs/reference/cypher/patterns.md); [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)
  - Explicit upper bounds above **500 hops** are rejected with `TraversalDepthExceeded` (exit 6). The limit can be raised to 2000 with `--max-traversal-depth` or `RELATE_MAX_TRAVERSAL_DEPTH`.
  - Unbounded `shortestPath()` returns `null` beyond 32 hops.
  - Variable-length patterns are not allowed in `CREATE` or `MERGE`.
- **CALL subqueries.** — [composing-clauses.md](https://relatedb.ai/docs/reference/cypher/composing-clauses.md)
  - Supported forms: `CALL { }`, `CALL (a,b) { }`, `CALL (*) { }`, `CALL () { }` and `OPTIONAL CALL`.
  - `IN TRANSACTIONS` supports `OF n ROWS` and `ON ERROR FAIL|CONTINUE|BREAK|RETRY`. `CONCURRENT` runs serially, and `RETRY` does not actually retry.
  - `EXISTS { }`, `COUNT { }` and `COLLECT { }` subqueries are supported, as are `UNION`, `NEXT` and `WHEN ... THEN ... ELSE`.
  - There is a fixed budget of 100,000 nested evaluation passes per statement for CALL subqueries.
- **Constraints.** — [schema-clauses.md](https://relatedb.ai/docs/reference/cypher/schema-clauses.md)
  - `IS UNIQUE` (node or relationship, composite allowed), `IS NOT NULL`, `IS KEY` / `IS NODE KEY`, and `IS :: <type>` / `IS TYPED` (single property only).
  - Creating a constraint fails if existing data violates it.
  - A unique constraint cannot be created while a range index exists on the same label and properties.
- **Indexes.** `CREATE [RANGE] INDEX`, `TEXT INDEX` (one property), `POINT INDEX`, `LOOKUP INDEX`, `VECTOR INDEX` and `FULLTEXT INDEX`. `BTREE` is rejected, and `OPTIONS` accepts only `indexConfig`. — [schema-clauses.md](https://relatedb.ai/docs/reference/cypher/schema-clauses.md)
- **Searching vector and full-text indexes.** — [differences-from-neo4j.md](https://relatedb.ai/docs/reference/cypher/differences-from-neo4j.md)
  - Use the `SEARCH` clause. `LIMIT` is required, and the score is only available through `SCORE AS`.
  - `db.index.vector.queryNodes` is deprecated. `db.index.vector.createNodeIndex` does not exist.
- **Temporal functions.** — [functions.md](https://relatedb.ai/docs/reference/cypher/functions.md)
  - Constructors: `date`, `time`, `localtime`, `datetime`, `localdatetime`, each with `.realtime`, `.statement` and `.transaction` variants.
  - Durations: `duration`, `duration.between`, `duration.inMonths`, `duration.inDays`, `duration.inSeconds`.
  - Truncation: the `*.truncate` family.
  - Other: `timestamp()`, `datetime.fromepoch` and `datetime.fromepochmillis`.
- **List and map functions.** `range`, `reduce`, `size`, `head`, `last`, `tail`, `reverse`, `coalesce`, `keys` and `properties`. — [functions.md](https://relatedb.ai/docs/reference/cypher/functions.md)
- **Unsupported compared with Neo4j.** — [differences-from-neo4j.md](https://relatedb.ai/docs/reference/cypher/differences-from-neo4j.md); [functions.md](https://relatedb.ai/docs/reference/cypher/functions.md)
  - APOC functions and procedures, and `gds.*`: use built-ins such as `string.join` and `db.schema.*` instead.
  - Multiple databases (`CREATE DATABASE` / `USE x`) and users/roles (`UnsupportedAdministrationCommand`).
  - `bolt://` URIs when embedded.
  - `CYPHER 5`: only `CYPHER 25` is accepted.
  - `LOAD CSV` from remote URLs: only local files under `--load-csv-dir` are allowed, and the feature is denied by default.
  - `exists(n.prop)`: use `IS NOT NULL` instead.
  - `asinh`, `acosh`, `atanh`.
  - `id()` works but is deprecated in favour of `elementId()`.
- **Conformance.** The suite derived from the Cypher Improvement Proposals (CIPs) reports 4942 passed, 924 failed and 51 skipped of 5917 scenarios. The project calls the failures a "tracked backlog". — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)
- The Neo4j blog claims "full Cypher and GQL coverage" with more than 30k test scenarios. That is stronger than the repo's own numbers above. — [Neo4j blog](https://neo4j.com/blog/agentic-ai/meet-relate-by-neo4j-an-embedded-database-for-ai-agents/)
- **Opt-in safe mode:** it refuses unlabelled `CREATE`/`MERGE` and refuses `MATCH` without `LIMIT` or a reducing aggregate. — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)

### Inferences
- ColdGuard's check queries are rack/contents/authority traversals of a few hops. Those are well inside the 500-hop default.
- Avoid `ALL SHORTEST` with relationship predicates inside the quantifier in the browser build, because of issue #1253 (§10).
- Use `string.join` and other built-ins, never APOC.

### Gaps
- The `expressions.md` page (list comprehensions, map projection) and `search.md` (exact full-text and vector `SEARCH` syntax) were not opened. Their existence is confirmed only by links on the docs index.

---

## 4. Concurrency, locking, timeouts and memory

### Takeaway
There is one writer process per store. A **directory store** allows read-only opens beside a live writer. A **single-file `.rl` store does not**: while a writer holds it, nobody else can open it, not even read-only (issue #1137). Statement timeouts and memory caps exist and are configurable. The whole graph must fit in RAM.

### Cited findings
- **Processes and threads.** — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)
  - "A directory-backed database can be used by only one process. It is not a multi-writer client/server system."
  - Threads in one process can read concurrently.
  - Overlapping writers get a `write-write conflict`, with no automatic retry.
  - There are 256 snapshot-pin slots per process.
- **Second opener.** A second writing opener fails with `storage locked` and exit code 5. — [differences-from-neo4j.md](https://relatedb.ai/docs/reference/cypher/differences-from-neo4j.md)
- **Read-only beside a writer.** — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
  - "A directory store can be opened read-only beside its writer. A `.rl` store can be opened only while no writer holds it."
- **Backups.** "A `.rl` file allows no second opener while a writer holds it." `relate clone` of a `.rl` file is refused while a writer holds it. — [backup-and-restore.md](https://relatedb.ai/docs/guides/storage/backup-and-restore.md)
- **Issue #1137.** — [issue #1137](https://github.com/relatedb/relate/issues/1137)
  - A read-only open of a `.rl` store held by another process fails with an opaque `Neo.DatabaseError.General.UnknownError` "internal error".
  - It was reproduced on 1.0.1, 1.3.0, 1.4.0 and 1.5.0.
  - The status is Backlog, with no maintainer response.
  - The reporter's workaround was to switch to a directory store.
- **Issue #1227:** "A forked process hangs in its first connect after a store has loaded". This matters for `multiprocessing` with `fork` on Linux/WSL. — [issues list](https://github.com/relatedb/relate/issues)
- **Timeouts.** `--timeout DURATION` sets a per-statement wall-clock bound, and a timed-out statement exits 7. `relate serve` defaults `--query-timeout-secs` to 30. — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **Memory and size caps.** — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/); [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)
  - `--logical-graph-size-limit` (unlimited by default).
  - `--expression-memory-limit` (256 MiB per value by default).
  - `--concurrent-logical-workspace-limit` (off by default).
  - The whole live graph must fit in RAM, with no spill to disk.
  - Query text is capped at 4 MiB.
- **Durability modes.** `--durability-mode full|everysecond|snapshot`, with `full` as the default. `--checkpoint-interval-secs` defaults to 300. — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **Positioning.** Relate is "closer to SQLite than to a clustered server". — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)

### Inferences
- ColdGuard's plan has the watchdog writing `fleet.rl` while the MCP server, CLI and dashboard read it. **That will fail with a `.rl` store.** Two ways around it:
  - Use a directory store as the runtime store, and produce `fleet.rl` with `relate clone` as the committed artifact.
  - Or have one process own the store and serve every reader, for example `relate serve` or ColdGuard's own Python process.

### Gaps
- Whether the lock is OS-level (and so works the same on Windows NTFS and in WSL2 on `/mnt/c`) is not documented. Storing the database on `/mnt/c` from WSL2 is a known source of trouble for file locks generally; this is unverified for Relate.

---

## 5. WASM / browser

### Takeaway
There is an official package, `@relate/relate-wasm`. However, **it cannot open a `.rl` file**: there is no API to load a store from bytes, a URL or a file. The browser build supports only an in-memory database or an OPFS store (OPFS requires a dedicated worker). It has **no transaction API**: `BEGIN` is a syntax error and every statement auto-commits. To get data in, run Cypher (for example `executeScript`) against an in-memory database.

### Cited findings
- **API.** — [WASM spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/spec.md)
  - Import with `import init, { RelateDb } from "@relate/relate-wasm"; await init();`.
  - `new RelateDb(readOnly?, preview?, options?)` opens `:memory:`.
  - `await RelateDb.open("opfs://<name>", readOnly?, ...)` opens a durable OPFS store, from a dedicated worker only.
  - "Filesystem paths and IndexedDB are rejected."
  - No API to load a store from bytes or to export one is documented.
- **Seeding.** The only way to get data in is Cypher: a `CREATE`, or `executeScript(script, params_json)` for several `;`-separated statements. — [browser guide](https://relatedb.ai/docs/guides/embed/browser.md); [WASM description](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/description.md)
- **No transactions.** "The browser build has no transaction API". `BEGIN` is a syntax error, and each statement commits on its own. `executeScript` "is not a transaction": it stops at the first error, and earlier statements stay applied. — [browser guide](https://relatedb.ai/docs/guides/embed/browser.md); [WASM spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/spec.md)
- Open issue #1246 asks for transactions in WASM: "no way to run statements in a transaction (no BEGIN/ROLLBACK or JS API)". — [issues list](https://github.com/relatedb/relate/issues)
- **Other WASM limits.** — [WASM spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/spec.md); [browser guide](https://relatedb.ai/docs/guides/embed/browser.md)
  - Single-threaded.
  - No statement timeout: run the engine in a worker and call `worker.terminate()` to stop a runaway query.
  - A Rust panic traps the module, and the instance must be replaced.
  - Only the JSON snapshot codec is available (no Parquet).
  - The preview opt-in cannot be set from WASM, according to the functions page.
  - Integers above `Number.MAX_SAFE_INTEGER` lose precision.
- **Tuning knobs.** The `options` object takes `maxTraversalDepth`, `expressionMemoryLimit`, `logicalGraphSizeLimit` and `safeMode`. No fixed size ceiling is stated. — [WASM spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/spec.md)
- **Browser support.** Only "Chrome 157 was checked" for module workers and OPFS. The guide "makes no claim about other browsers". — [browser guide](https://relatedb.ai/docs/guides/embed/browser.md)
- **Static hosting.**
  - Serve `relate_bg.wasm` with `Content-Type: application/wasm`; it loads anyway otherwise, just more slowly. — [browser guide](https://relatedb.ai/docs/guides/embed/browser.md)
  - The files to serve are `relate.js`, `relate_bg.wasm`, `js/` and `snippets/`. — [WASM spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/spec.md)
  - No GitHub Pages example was found.
  - The playground lives in a separate `relate-web` repo. — [WASM description](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/description.md)
- **Open WASM issues.** — [issues list](https://github.com/relatedb/relate/issues)
  - #1253: a quantified `ALL SHORTEST` with a relationship predicate never finishes.
  - #1156: the traversal-depth limit cannot be raised in the browser; `{1,500}` throws `RangeError`.
  - #880: `ORDER BY`, deep `SKIP` and `UNION ALL` scale with graph size.

### Inferences
- The SCOPE's "browser opens a committed `.rl` file" is **not possible as documented**. Fallback:
  - At build time, export the fleet graph to a Cypher seed script (or JSON) committed next to `fleet.rl`.
  - In the browser, `fetch()` the script and run `executeScript` into `new RelateDb()` (in memory).
  - Generate the seed script from `fleet.rl` with a Python exporter or a `relate query` dump, so both come from the same source.
- Browser "dry runs" cannot use rollback. Rebuild a fresh in-memory `RelateDb` from the seed per scenario instead, or apply the change then undo it with inverse Cypher.
- No COOP/COEP headers are mentioned, so GitHub Pages (which cannot set custom headers) is probably fine for in-memory use. Unverified.

### Gaps
- Bundle size, and whether GitHub Pages serves `.wasm` as `application/wasm`. GitHub Pages generally does, but that was not verified here.
- Whether `@relate/relate-wasm` on npm is at version 1.5.0. The npm page was not opened.

---

## 6. MCP server

### Takeaway
`relate serve --mcp stdio --database PATH --read-only` exists. It exposes three tools: `get_schema`, `read_cypher` and `write_cypher`. In read-only mode `write_cypher` is not listed at all, and `read_cypher` refuses any write or DDL.

### Cited findings
- **Transports.** — [MCP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/mcp/spec.md)
  - stdio: `relate serve --mcp stdio --database PATH`, newline-delimited JSON-RPC that exits at stdin EOF.
  - HTTP: `--mcp PORT`, stateless streamable HTTP. Legacy SSE is not implemented.
- **Tools.** — [MCP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/mcp/spec.md)
  - `get_schema`, with optional `sample_size` (default 1000; -1 for a full scan).
  - `read_cypher` and `write_cypher`, each taking `statement` (required), `parameters` (object) and `timeout_seconds`.
  - No resources or prompts are exposed.
- **Read-only behaviour.** `read_cypher` accepts only pure reads; others are refused with "Only MATCH queries are allowed for read-query". `write_cypher` is not listed under `--read-only` or `--read-only=live`. — [MCP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/mcp/spec.md)
- **Read-only serve.** On `relate serve`, read-only means no writer lease is taken and the store is never created. The MCP surface does not list `write_cypher`. — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **Auth.** stdio has no auth. HTTP uses Basic auth (realm `relate`), set with `--auth user:pw`, `RELATE_AUTH`, or a generated token. — [MCP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/mcp/spec.md)
  - The generated token is printed on stderr and **saved as a `<dir>.auth-token` sibling file**.
  - A non-loopback `Origin` gets 403.
- **Timeouts.** The default statement timeout is 30 s (`--query-timeout-secs`), and `timeout_seconds` can override it per call (added in 1.4.0). — [MCP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/mcp/spec.md); [GitHub releases](https://github.com/relatedb/relate/releases)
- **Open issue #1134:** "MCP write_cypher: CREATE ... RETURN gives a column but no rows". — [issues list](https://github.com/relatedb/relate/issues)

### Inferences
- `relate serve --mcp stdio --read-only --database data/fleet.rl` gives a generic read-only Cypher MCP. However, a `.rl` file cannot be opened read-only while the watchdog writes it (§4). Pair it with a directory runtime store, or a snapshot `.rl` produced by `relate clone`.
- ColdGuard's own `mcp_server.py` (a "can I push this?" tool returning a verdict and path) is still needed for domain logic. Relate's MCP only gives raw Cypher. Both can be offered.
- Add `*.auth-token` to `.gitignore`.

### Gaps
- No row cap is documented for MCP results.

---

## 7. HTTP server, Query API and `--read-only=live`

### Takeaway
`relate serve --http PORT` implements the Neo4j Query API v2, including explicit transactions (begin, run, commit, rollback with `DELETE`). `--read-only=live` follows another process's WAL so readers see new commits, but **only for directory stores. It is refused for `.rl` files and `:memory:`.**

### Cited findings
- **Endpoints.** — [HTTP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/http/spec.md)

  | Method and path | Purpose |
  |---|---|
  | `GET /` | Discovery document |
  | `POST /db/{db}/query/v2` | Auto-commit statement |
  | `POST /db/{db}/query/v2/tx` | Begin a transaction (201) |
  | `POST /db/{db}/query/v2/tx/{id}` | Run a statement in the transaction |
  | `POST /db/{db}/query/v2/tx/{id}/commit` | Commit |
  | `DELETE /db/{db}/query/v2/tx/{id}` | Roll back (202) |

- **Request body.** `statement`, `parameters`, `includeCounters` and `maxExecutionTime`. The response has `data.fields`, `data.values`, `counters` and `timings`. — [HTTP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/http/spec.md)
- **Auth and CORS.** — [HTTP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/http/spec.md)
  - Auth is Basic, none, or custom (Bearer). A failure returns 401 after a 1 s delay.
  - The CORS default allowlist is loopback plus `browser.neo4j.io` and `console.neo4j.io`. `--origin` replaces the list.
- **HTTP limits.** — [HTTP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/http/spec.md)
  - Statement timeout 30 s: 408 if it fires before the first row.
  - Idle transactions expire after 60 s (404, code `42N90`).
  - At most 128 open transactions (429).
  - At most 128 connections.
- **`accessMode: "READ"`** is honoured only on transaction routes; the auto-commit route ignores it. — [HTTP spec](https://raw.githubusercontent.com/relatedb/relate/main/docs/api/http/spec.md)
- **Serve flags.** `relate serve --database ./friends --bolt 7687 --http 7474 --mcp 7475` runs all surfaces on one store, loopback only by default. `--host` changes the bind address; there is no `--bind`. — [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md); [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **`--read-only[=snapshot|live]`.** — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
  - `snapshot` (the default) freezes state at open.
  - `live` "follows a directory store's WAL. It is refused for `.rl` files and `:memory:`."
  - The value must be attached (`--read-only=live`).
- 1.5.0 added "read-only session enforcement" and READ access mode on Bolt. — [GitHub releases](https://github.com/relatedb/relate/releases)

### Inferences
- For the live dashboard, run the watchdog writing to a **directory** store (for example `data/fleet_live/`). Then serve it with `relate serve --database data/fleet_live --http 7474 --read-only=live` for the dashboard and `--mcp stdio --read-only=live` for agents.
- The HTTP transaction routes give a second dry-run path: begin, write, query, then `DELETE`. This is useful if the decision core ever runs out of process.
- The browser dashboard calling `localhost:7474` from a GitHub Pages origin would be blocked by the CORS allowlist unless `--origin` is set. For the static site, use WASM instead.

### Gaps
- None material.

---

## 8. `relate clone` / `relate pull` / sync

### Takeaway
**There is no Relate-to-Relate sync or remote.** `relate clone` copies a whole store between layouts (directory and `.rl`, plus codec changes). It is the documented backup tool. `relate pull` and `relate push` exchange subgraphs with a **Neo4j/Aura** instance over Query API v2, not with another Relate store. Edge-to-fleet aggregation has to be done by ColdGuard itself.

### Cited findings
- **clone.** `clone SOURCE DEST` "copies a store between directory and `.rl` layouts". `--to-snapshot-format parquet|json|markdown` transcodes the codec. `--wal-dir` fails with a `.rl` source. — [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md); [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **Clone behaviour.** — [backup-and-restore.md](https://relatedb.ai/docs/guides/storage/backup-and-restore.md); [GitHub releases](https://github.com/relatedb/relate/releases)
  - It "does not follow later commits", so it is a snapshot.
  - It can clone a directory store while a writer is active, but not a `.rl` file that is held open.
  - In 1.5.0 it carries `relate.yaml` across.
- **pull and push.** `pull` / `push` "mirror a subgraph to or from a Neo4j/Aura instance via Query API v2". — [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md)
  - `pull --from FILE`: an env file with `NEO4J_URI`, `NEO4J_USERNAME` and so on. `--query` is required, and every statement must return graph elements. `--database` is the destination.
  - `push --to CREDS` takes "an env file, or a Query API URI". Selectors are `--query`, `--labels` or `--types`.
  - Push conflict handling: `--merge-key`, `--nodes-update add|replace|skip`, `--rel-mode keyed|structural|create`, `--updated-at`.
  - Push supports `--dry-run` and `--json`.
  — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **Neo4j/Aura framing.** The docs index lists "pull-from-neo4j" and "push-to-neo4j" guides. — [docs index](https://relatedb.ai/docs/)
- The Neo4j blog describes pulling a subgraph from Aura, pushing results back, and checking a single file into GitHub. — [Neo4j blog](https://neo4j.com/blog/agentic-ai/meet-relate-by-neo4j-an-embedded-database-for-ai-agents/)

### Inferences
- **Unverified idea:** because `relate serve --http` implements Query API v2, `relate push --to http://127.0.0.1:7474` from an edge store into a fleet store running under `relate serve` might work, using `--merge-key` for idempotent aggregation. Nothing in the docs says push targets a Relate server, so this is a Day-1 experiment, not a plan.
- **Safe fallback** for edge-to-fleet aggregation: a Python sync job. It opens each edge `.rl` with `read_only=True` while the edge writer is stopped, or reads a `relate clone` snapshot. It reads the nodes and relationships and `MERGE`s them into the fleet store on a stable key (`store_id` plus local id), in one transaction per edge.
- Snapshots are fully supported: `relate clone data/fleet_live data/fleet.rl`.

### Gaps
- The pull-from-neo4j and push-to-neo4j guide pages were not opened, so it is not confirmed whether a Relate server can be the remote.

---

## 9. Store format migration and backups

### Takeaway
A newer release that opens a store writable **migrates it forward, and older releases cannot open it afterward**. A `--read-only` open never migrates. Back up before upgrading. A `.rl` file can be copied or cloned only when no process has it open.

### Cited findings
- **Migration.** Back up before a newer release opens the store writable. That open "migrates the store forward, and older releases can't open it afterward". A `--read-only` open never writes, checkpoints or migrates. — [backup-and-restore.md](https://relatedb.ai/docs/guides/storage/backup-and-restore.md)
- **1.5.0 markers.** 1.5.0 adds `.relate.lock` / `.relate.writer` markers, and older stores are adopted at their first writable open. A read-only open of an unadopted store prints a one-line repair instruction. Under 1.2.0, read-only opens of unadopted stores were refused. — [GitHub releases](https://github.com/relatedb/relate/releases)
- **Read-only opens and migration.** `--read-only` opens "without writing, checkpointing, or migrating". — [CLI flags](https://relatedb.ai/docs/reference/cli/flags/)
- **Backup and restore.** — [backup-and-restore.md](https://relatedb.ai/docs/guides/storage/backup-and-restore.md)
  - "A `.rl` file holds its WAL inside it", so `cp` is a valid backup when no process has it open.
  - To restore, stop all processes, move the damaged store aside, and run `relate clone` from the backup.
  - Clone writes either layout from either layout.
- **Withdrawn formats.** JSON GraphStore files, Lance directories and `--legacy` flags have been withdrawn. To import an old `.db`, copy it to `<dir>/graph.json`. — [limitations.md](https://raw.githubusercontent.com/relatedb/relate/main/docs/limitations.md)
- **Store layouts.** — [README](https://raw.githubusercontent.com/relatedb/relate/main/README.md)
  - `.rl` is a single host file containing the WAL, snapshot and catalog.
  - The default layout is a directory of Parquet shards. A JSON (`graph.json`) codec is also available.

### Inferences
- If a judge installs a newer `relate-db` than the one that built `data/fleet.rl`, a **writable** open migrates the committed file. Git will show it modified, and older versions can no longer read it.
- To avoid that, have the demo and tests open the committed store with `read_only=True` (or a temp copy), and pin `relate-db==1.5.0`.
- If 1.5.x requires adoption markers, a read-only open of a store built by an older release may print a "repair" instruction. Build the committed store with the pinned version.

### Gaps
- No git-specific guidance exists. It is unclear whether the `.relate.lock` / `.relate.writer` markers are created beside a `.rl` file. They should be gitignored if they are.

---

## 10. Known open issues relevant to ColdGuard

### Takeaway
The repo has about 20 open issues. Those that touch ColdGuard's plan are: `.rl` read-only beside a writer (#1137), no transactions in WASM (#1246), a WASM `ALL SHORTEST` hang (#1253), the WASM depth limit (#1156), fork hangs (#1227) and an MCP `CREATE ... RETURN` bug (#1134). No Windows-specific issue is open.

### Cited findings
- Open issues seen — [issues list](https://github.com/relatedb/relate/issues):
  - #1253: relate-wasm, a quantified `ALL SHORTEST` with a relationship predicate never finishes.
  - #1246: relate-wasm has no transactions (no BEGIN/ROLLBACK).
  - #1227: a forked process hangs on its first connect after a store has loaded.
  - #1163: two-hop `MATCH` slows down once a node has 256 or more outgoing edges.
  - #1156: relate-wasm depth limit cannot be raised; `{1,500}` throws `RangeError`.
  - #1137: a `.rl` store cannot be opened read-only while another process holds it.
  - #1134: MCP `write_cypher` with `CREATE ... RETURN` returns no rows.
  - #1133: the `TraversalDepthExceeded` message suggests a flag that cannot exceed 2000.
  - #1102: `EXISTS` with a bounded variable-length pattern is much slower than `MATCH ANY SHORTEST`.
  - #880: windowing a large graph (`ORDER BY`, deep `SKIP`) in WASM scales with graph size.
  - #860: RBAC requested.
- #1137 detail: Backlog label, no maintainer comment, reproduced on 1.0.1 through 1.5.0. — [issue #1137](https://github.com/relatedb/relate/issues/1137)

### Inferences
- If a sensor or controller node has 256 or more edges, for example a single `Fleet` hub linked to every reading, #1163 could slow the checks. Keep high-fan-out hubs out of hot traversal paths, or bucket them.
- Prefer `MATCH ANY SHORTEST` over `EXISTS { ()-[*1..n]-() }` for reachability checks (#1102).

### Gaps
- Closed issues and issue labels were not reviewed.

---

## 11. Hackathon rules about Relate usage

### Takeaway
I could not verify the rules. `https://relate.devpost.com/rules` returned **HTTP 403**, so per the instructions I did not retry it.

### Cited findings
- The Neo4j blog confirms the "Relate by Neo4j Hackathon" is a month-long online event at relate.devpost.com. — [Neo4j blog](https://neo4j.com/blog/agentic-ai/meet-relate-by-neo4j-an-embedded-database-for-ai-agents/)

### Gaps
- Unverified rule details: the required Relate mode, the committed-store requirement, the `relate` topic tag and the 30% rubric weight. Use the team's own copy of the rules (SCOPE §10) as the authority.

---

## Implications for ColdGuard

### Feature verdict table

| Planned feature | Status | Doc URL | Fallback / note |
|---|---|---|---|
| Python package `relate-db` (`import relate`), Windows x86-64 wheel | **Exists** (1.5.0, Dec 1 2026) | https://pypi.org/project/relate-db/ | Pin `relate-db==1.5.0`. No Windows arm64 wheel. |
| Single-file `.rl` store committed to repo | **Exists**, with a major limit | https://relatedb.ai/docs/reference/cli/flags/ ; https://relatedb.ai/docs/guides/storage/backup-and-restore.md | A `.rl` file allows no other opener (not even read-only) while a writer holds it. Use a directory store at runtime and `relate clone` it to `data/fleet.rl` for the commit. |
| One `.rl` per store, "synced to a fleet graph" | **Missing** (no Relate-to-Relate sync) | https://raw.githubusercontent.com/relatedb/relate/main/README.md | Python aggregator: read each edge store `read_only=True` or a clone snapshot, then `MERGE` into the fleet store on `(store_id, local_id)`. `relate push` to a local `relate serve --http` is an unverified option to test. |
| Read-only opens | **Exists** | https://raw.githubusercontent.com/relatedb/relate/main/docs/api/python/spec.md | `relate.connect(path, read_only=True)` / `--read-only`. Never migrates. Fails on a `.rl` file held by a writer (#1137). |
| Transactions with rollback (dry runs) | **Exists** in Python and HTTP; **missing** in WASM | https://pypi.org/project/relate-db/ ; https://raw.githubusercontent.com/relatedb/relate/main/docs/api/http/spec.md ; https://relatedb.ai/docs/guides/embed/browser.md | Python: `conn.autocommit=False` … `conn.rollback()`. Single-level only, no savepoints. Browser: rebuild an in-memory DB from the seed script per scenario. |
| Quantified path patterns / var-length / SHORTEST | **Exists** | https://relatedb.ai/docs/reference/cypher/patterns.md | 500-hop default bound. Avoid `ALL SHORTEST` with relationship predicates inside the quantifier in WASM (#1253). |
| Constraints and indexes (unique, key, full-text, vector) | **Exists** | https://relatedb.ai/docs/reference/cypher/schema-clauses.md | Use the `SEARCH` clause, not `db.index.*` procedures. No APOC. |
| Read-only MCP (`relate serve --mcp stdio --read-only`) | **Exists** | https://raw.githubusercontent.com/relatedb/relate/main/docs/api/mcp/spec.md | Tools: `get_schema` and `read_cypher` (`write_cypher` hidden). Cannot open a `.rl` file held by the watchdog, so point it at a directory store with `--read-only=live`, or at a cloned snapshot. Keep ColdGuard's own domain MCP server for verdicts. |
| `relate serve --read-only=live` + HTTP Query API | **Partial**: directory stores only | https://relatedb.ai/docs/reference/cli/flags/ | `live` is refused for `.rl`. Watchdog writes `data/fleet_live/` (directory) and the dashboard reads it via `--http` with `--read-only=live`. |
| `relate clone` for snapshots | **Exists** | https://relatedb.ai/docs/guides/storage/backup-and-restore.md | Directory to `.rl` while a writer runs works; `.rl` source only when idle. |
| `relate pull` for edge→fleet sync | **Missing for this purpose** (pull is Neo4j/Aura → Relate) | https://relatedb.ai/docs/reference/cli/flags/ | Same aggregator fallback as above. |
| WASM build opening a committed `.rl` over HTTP on GitHub Pages | **Missing** (no load-from-bytes; memory or OPFS only; no transactions) | https://raw.githubusercontent.com/relatedb/relate/main/docs/api/wasm/spec.md ; https://relatedb.ai/docs/guides/embed/browser.md | Commit a Cypher seed script generated from `fleet.rl`. In the page: `fetch()`, then `executeScript()` into `new RelateDb()` (in memory) inside a worker. Only Chrome is officially checked. |
| `relate upgrade` on Windows | **Effectively missing** | https://raw.githubusercontent.com/relatedb/relate/main/README.md | Rerun `irm https://relatedb.ai/install.ps1 \| iex`, or use pip, which is enough for ColdGuard. |
| Extensions | **macOS/Linux only** (channel scope darwin/linux) | https://raw.githubusercontent.com/relatedb/relate/main/docs/api/extensions/spec.md | Not needed. Use WSL2 if ever wanted. |

### Required architecture adjustments
1. **Two-store layout.**
   - `data/fleet_live/` (directory store, gitignored or reset by a script) is the runtime store the watchdog and gateway write to.
   - `data/fleet.rl` is the committed, reproducible snapshot, regenerated with `relate clone data/fleet_live data/fleet.rl`.
   - Demos and tests that touch the committed file open it `read_only=True`, or copy it to a temp path first. This avoids migration and lock conflicts.
2. **One writer process.** The watchdog, gateway and decision core share a single writable owner (one Python process with one DB thread or a queue). Readers (MCP, dashboard) attach with `--read-only=live` to the directory store.
3. **Browser.** Ship `web/fleet_seed.cypher`, generated from `fleet.rl`, plus the `@relate/relate-wasm` bundle. Replay attacks by rebuilding the in-memory DB per scenario, since there is no rollback in WASM.
4. **Fleet aggregation.** Write it in Python using `MERGE` on stable keys. Do not describe `relate pull` as a sync mechanism.
5. **.gitignore:** `*.auth-token`, `.relate.lock`, `.relate.writer`, `data/fleet_live/`.

### Risks to test first on Day 1 (in order)
1. **Python dry run.** On Windows, with `pip install relate-db==1.5.0`: `connect` with `autocommit=False`, `CREATE`/`SET`, then a `MATCH` that must see the uncommitted write, then `rollback()`, then confirm the data is gone. Also check how `with conn:` behaves on an exception.
2. **`.rl` lock behaviour on Windows.** Hold `fleet.rl` writable in process A, then try a `read_only=True` open in process B. Expect a failure (#1137) and confirm what the error looks like. Repeat with a directory store plus `--read-only=live`, and confirm B sees new commits from A.
3. **Clone round-trip.** `relate clone data/fleet_live data/fleet.rl` while the writer is running, then a read-only open of the `.rl` file, all on Windows. Check that git sees no diff after a read-only open, and that no `.relate.*` marker appears next to the `.rl` file.
4. **WASM seed path.** Static page on GitHub Pages: load `@relate/relate-wasm`, `fetch` the seed script, `executeScript` it into `new RelateDb()`, and run the main QPP/SHORTEST checks. Measure load time at the demo fleet size, and test Firefox and Safari (only Chrome is documented). Avoid quantified `ALL SHORTEST` with relationship predicates (#1253) and bounds near 500 (#1156).
5. **MCP read-only.** `relate serve --mcp stdio --read-only=live --database data/fleet_live`: confirm `tools/list` shows only `get_schema` and `read_cypher`, and that a `CREATE` through `read_cypher` is refused.
6. **(Optional) `relate push`** from an edge store to a local `relate serve --http` fleet store with `--merge-key`. If it works, it is a better "uses Relate" story for fleet aggregation. If not, use the Python aggregator.
7. **WSL2.** If any component runs in WSL2, keep stores on the Linux filesystem, not `/mnt/c` (locking is unverified there). Do not use `multiprocessing` with fork after a store is open (#1227); use `spawn`.
8. **Version drift.** Run `relate upgrade --check` / `pip index versions relate-db` before submission. If 1.5.1 or later ships before Dec 12, decide deliberately whether to upgrade, because a writable open migrates the committed store forward.
