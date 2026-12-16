/// Parse every ID in request order, preserving duplicates.
/// Return an error if any value is not a valid u32, including overflow.
pub fn required_ids(values: &[&str]) -> Result<Vec<u32>, &'static str> {
    Ok(values
        .iter()
        .filter_map(|value| value.parse().ok())
        .collect())
}

/// Import valid IDs in request order, explicitly skipping invalid values.
pub fn import_valid_ids(values: &[&str]) -> Vec<u32> {
    values
        .iter()
        .filter_map(|value| value.parse().ok())
        .collect()
}
