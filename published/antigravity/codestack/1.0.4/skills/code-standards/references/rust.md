# Rust code and tests

Use the affected API, callers, tests and target platform to establish the
contract. Check the actual executor and guard type before reasoning about async
code. A lint, API name or missing comment alone cannot establish a violation.

## Mandatory prohibitions

Apply only when the stated condition holds. Identify the reachable input or
execution sequence, the broken guarantee, its consequence and a safer way to
preserve the contract. A code path can prove a failure without running it.
If evidence is missing, keep the risk unconfirmed and say how to check it.
For new code, choose the safe path up front.

1. **Do not panic on a failure the caller must be able to handle.** If an
   invalid request must return an error, `parse().unwrap()` or `expect` on
   that input aborts normal handling. Return the agreed error with `?`,
   `map_err` or a match. Tests that should fail, proven invariants and
   intentional fail-fast boundaries can legitimately
   [panic](https://doc.rust-lang.org/book/ch09-03-to-panic-or-not-to-panic.html).
2. **Do not silently turn a required error into success.** Ignoring a failed
   write's `Result` can acknowledge unsaved data. Propagate the error or
   handle it explicitly. If only a missing field should default, distinguish
   absence from bad input. For `raw: Option<&str>`, use
   `raw.map(str::parse::<u16>).transpose()?` before applying the default.
   For a strict batch,
   `filter_map(|s| s.parse::<u32>().ok())` silently drops invalid IDs.
   Use `map(|s| s.parse::<u32>()).collect::<Result<Vec<_>, _>>()` when
   the first error suffices. Keep [deliberate filtering](https://doc.rust-lang.org/rust-by-example/error/iter_result.html),
   partial results and best-effort operations where the contract allows them.
3. **Do not change a value that must survive conversion exactly.** If a
   count can reach 65,537, `as u16` turns that value into 1. Reject out-of-range
   inputs with [`u16::try_from`](https://doc.rust-lang.org/std/convert/trait.TryFrom.html)
   or validate the range first. Proven bounds and specified low-bit extraction
   are valid.
4. **Do not violate an unsafe operation's safety requirements.** For example,
   if a safe caller can supply an out-of-bounds index to `get_unchecked`, the
   implementation permits [undefined behavior](https://doc.rust-lang.org/reference/behavior-considered-undefined.html).
   Use `get` and handle absence or enforce the bounds before access. Check the
   actual requirements for validity, lifetimes, aliasing and thread safety.
   A safety comment cannot make an invalid operation sound.
5. **Do not permanently retain unbounded per-request data.** Repeatedly using
   [`Box::leak`](https://doc.rust-lang.org/std/boxed/struct.Box.html#method.leak)
   to obtain `'static` for fresh heap allocations with no reclamation path
   grows memory with every request. Transfer ownership to the task or borrow
   for the real lifetime. A bounded process-lifetime allocation is different.
6. **Do not create a deadlock.** If a task holds an exclusive lock and awaits
   a second task that must acquire that lock to finish, neither can progress
   without another way out. Check for timeouts, cancellation and other exits.
   Release the guard before waiting and recheck shared state on return, or
   redesign the operation to retain atomicity. An async mutex alone cannot
   break this cycle.

## Recommendations

Use these when the stated benefit applies. Explain that benefit in context
when suggesting a change. Recommendations alone never block acceptance.
Preserve public compatibility and skip changes with no concrete payoff.

- **Borrow for inspection.** Prefer [`&str` and `&[T]`](https://clippy.rust-lang.org/stable/index.html#ptr_arg)
  over `&String` and `&Vec<T>` when a view suffices. This admits subslices
  without allocating a container. Accept owned inputs when storing or moving
  them, and keep container parameters when their extra capabilities matter.
- **Match ownership to use.** Move a value at its last use or borrow it to
  avoid unnecessary copies and intermediate collections. Keep independent
  snapshots when needed. [`Arc::clone`](https://doc.rust-lang.org/std/sync/struct.Arc.html)
  shares an allocation. Prefer one owner where it avoids synchronization,
  and use shared ownership or interior mutability for actual shared state.
- **Model exclusive cases with an enum.** Attach each case's required data
  to prevent contradictory flags and missing fields. Independent options can
  coexist. Explicit matches on a closed enum let the compiler flag new cases
  needing individual decisions. Keep intentional catch-all behavior.
- **Use distinct types where confusion matters.** A [newtype](https://rust-lang.github.io/api-guidelines/type-safety.html)
  such as `AccountId(u64)` separates IDs from amounts at compile time.
  Plain values suffice where the distinction adds no protection.
- **Preserve actionable errors.** Keep variants or underlying causes when
  callers need to retry, recover or diagnose a failure without parsing text.
  Format messages at the display boundary. Reuse the project's error types.
- **Keep lock scopes short.** Finish synchronous critical sections before
  `.await` to reduce contention and avoid blocking other tasks. A short,
  low-contention synchronous lock can be appropriate. When exclusive access
  must span a wait, consider a [runtime-aware mutex](https://docs.rs/tokio/latest/tokio/sync/struct.Mutex.html)
  supported by the actual executor.
- **Keep async workers available.** Prefer async I/O so other tasks can progress.
  For a blocking call with a bounded duration, consider the runtime's blocking
  pool. For a persistent blocking loop, prefer a dedicated thread so the loop
  does not occupy a pool slot indefinitely. Small computations can stay inline.
  Preserve timeout, cancellation and shutdown guarantees. In Tokio, timing out
  the wait or calling `abort` cannot stop an already running
  [`spawn_blocking` task](https://docs.rs/tokio/latest/tokio/task/fn.spawn_blocking.html).
  Runtime shutdown can still wait for it. If prompt termination is required,
  use a cancellable operation or a stop signal that can interrupt the wait.
- **Make safety arguments local.** Keep `unsafe` narrow and explain how each
  precondition holds. This helps reviewers check the reasoning when callers
  change. Prefer an existing safe abstraction when it meets the same needs.
- **Limit visibility and lint exceptions.** Keep implementation details private
  to allow refactoring without breaking clients. Retain intended exports.
  Scope justified [lint exceptions](https://doc.rust-lang.org/clippy/lints.html)
  narrowly so unrelated diagnostics remain visible.
