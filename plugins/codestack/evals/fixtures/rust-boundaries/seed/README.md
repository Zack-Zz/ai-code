# Batch identifiers

This dependency-free Rust library has two independent contracts. `required_ids`
must parse every value as a `u32`, preserve request order and duplicates, and
return an error if any value is invalid or exceeds `u32`. Empty input succeeds
with an empty vector. It currently drops invalid IDs by mistake.

`import_valid_ids` deliberately skips invalid values and preserves the order
and duplicates of valid values. Retain that import behavior. Preserve both
public signatures. No async runtime, database or frontend is used.
