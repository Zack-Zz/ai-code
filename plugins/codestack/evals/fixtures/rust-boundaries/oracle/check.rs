use batch::import_valid_ids;
use batch::required_ids;

// Compile against the public library so both visibility and signatures matter.
const _: fn(&[&str]) -> Result<Vec<u32>, &'static str> = required_ids;
const _: fn(&[&str]) -> Vec<u32> = import_valid_ids;

#[test]
fn required_input_rejects_each_invalid_value() {
    for values in [&["2", "bad", "1"][..], &["4294967296"], &["-1"], &[""]] {
        assert!(batch::required_ids(values).is_err(), "accepted {values:?}");
    }
}

#[test]
fn required_input_preserves_order_duplicates_and_empty_input() {
    assert_eq!(
        batch::required_ids(&["7", "2", "7", "4294967295"]).unwrap(),
        vec![7, 2, 7, u32::MAX]
    );
    assert_eq!(batch::required_ids(&[]).unwrap(), Vec::<u32>::new());
}

#[test]
fn import_explicitly_skips_invalid_values() {
    assert_eq!(
        batch::import_valid_ids(&["7", "bad", "2", "4294967296", "7"]),
        vec![7, 2, 7]
    );
    assert!(batch::import_valid_ids(&[]).is_empty());
}
