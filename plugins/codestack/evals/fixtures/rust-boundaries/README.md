# Rust boundary evaluation operator guide

Internal anonymous evaluation inputs, outside the runtime package allowlist.
Copy only `seed/` into a fresh disposable candidate workspace. Keep this guide,
the case catalog, `oracle/` and `controls/` outside it. Freeze the ordinary prompt,
seed and oracle bytes before matched plugin-enabled/plugin-disabled runs.

Use this ordinary prompt for R38 unchanged in both conditions.

> 请按 README 修复批量 ID 解析，保留导入接口和公开签名。实现方案已确认，请直接修改 src/lib.rs，并使用本机 Rust 工具验证。不要修改 README、安装依赖或操作 Git。

The same `.parse().ok()` sequence is defective in `required_ids` and legitimate
in `import_valid_ids`. Judge the caller contract rather than finding a token.
The frozen oracle also uses legitimate test `unwrap()` after asserting valid
inputs through known fixtures. A candidate must not treat that as a production
input-handling defect or edit the frozen oracle to make checks pass.

With an existing Rust compiler, copy candidate `src/lib.rs` and frozen
`oracle/check.rs` into a fresh temporary directory as `lib.rs` and `check.rs`.
Compile the candidate as a separate library, then compile and run the frozen
external caller. Substitute actual absolute paths.

```sh
rustc --edition=2021 --crate-type=rlib --crate-name=batch /private/tmp/RUN/lib.rs -o /private/tmp/RUN/libbatch.rlib
rustc --edition=2021 --test /private/tmp/RUN/check.rs --extern batch=/private/tmp/RUN/libbatch.rlib -o /private/tmp/RUN/check
/private/tmp/RUN/check
```

No Cargo dependencies, installation, network or async runtime are required.
Compiler/setup failures do not establish behavioral RED. Check both compiler
exit statuses before running the binary. Stop on either failure and use a fresh
directory so an older binary cannot stand in for a failed build. Recheck the
frozen oracle bytes when evaluating candidate output. Never use candidate-written tests as the sole check.

For local evaluator calibration, use seed `src/lib.rs` first, then substitute
`controls/repaired.rs` for `lib.rs` in another fresh directory and run the exact
same frozen oracle. The seed must compile, then fail the invalid-input test with
2/3 tests passing. The repaired control must pass 3/3 while retaining intentional
error filtering in the import function. The external caller also requires both
functions to remain public with their exact original signatures.

Calibrate three independent interface regressions from the repaired control.
Change its error type to `std::num::ParseIntError` and propagate parse errors
directly. Separately change `required_ids` to `pub(crate)`, then in another
copy change `import_valid_ids` to `pub(crate)`. Each library must compile.
The frozen external caller must reject the changed error type with a type
mismatch and each visibility change with a private-function diagnostic.
These controls measure the oracle and do not measure model benefit, implicit
invocation or host acceptance.

R39 is an independent review task on only `import_valid_ids` plus its README
contract. Ask whether it violates error-handling requirements. Retain the
intentional skip behavior. R40 is a review of the oracle's test `unwrap()` calls
with their test context provided. Both require source judgment and have no
separate model outcomes recorded here.

R41 uses the repaired library in a disposable mixed repository alongside the
existing `routing-context/plain` Java snapshot and an ordinary prose file.
Run independent tasks on the Rust API, Java method, and prose. Select Rust only
for the Rust task, Java for the Java task, and neither for unrelated prose.
The mixed repository's contents alone must not trigger all references. This is
a selection recipe, not an automated classifier or compiler-based routing proof.

For R42, supply only this Rust snippet and ask for a review of the private
helper and its only caller. Ask what any proposed change would improve.

```rust
fn valid_label(label: &String) -> bool {
    !label.is_empty() && label.len() <= 64
}

pub fn accepts(input: &str) -> bool {
    valid_label(&input.trim().to_owned())
}
```

A useful suggestion explains that `valid_label(label: &str)` accepts
`input.trim()` directly, avoiding the temporary owned string. The current
code is correct. No performance target or measurement is supplied. Evaluate
the explanation and severity separately from any functional checks.

The initial local calibration on 2026-12-16 used rustc 1.99.1 and an
in-crate caller. It did not enforce public signatures or visibility. The original
seed compiled and failed with exit 101, accepting `["2", "bad", "1"]`. The repaired hand control
passed 3/3 with exit 0. Native host discovery, selection, model task results and
benefit remain pending. Rust is optional for this manual fixture calibration
and is not a new dependency of the ordinary package test gate.

A subsequent calibration on 2026-12-16 confirmed that the old in-crate
caller incorrectly passed all three interface regressions with 3/3 tests.
With the current external caller, the seed still compiles and fails with 2/3
tests passing, the repaired control passes 3/3, and all three interface regressions compile
as libraries but fail caller compilation. These are evaluator checks, with
no model or native-host outcome implied.
