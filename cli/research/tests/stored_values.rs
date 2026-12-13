use std::error::Error;
use std::path::Path;

use corpus::frontmatter::FrontmatterState;
use research::topic::counts::StoredCount;
use research::topic::member::Fields;
use research::topic::member::Frontmatter;
use research::topic::member::Member;
use research::topic::stored::StoredValue;
use research::topic::stored::StructureKind;

type TestError = Box<dyn Error>;

const STORED_VALUE_ROWS: usize = 11;

struct Row {
    yaml: String,
    stored: String,
}

fn rows() -> Result<Vec<Row>, TestError> {
    let path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("tests/fixtures/stored-values.tsv");
    let text = std::fs::read_to_string(path)?;
    let mut lines = text.lines().filter(|line| !line.starts_with('#'));
    assert_eq!(lines.next(), Some("yaml\tstored"));
    lines
        .map(|line| {
            let (yaml, stored) =
                line.split_once('\t').ok_or("a row has two columns")?;
            Ok(Row {
                yaml: yaml.to_owned(),
                stored: stored.to_owned(),
            })
        })
        .collect()
}

fn expected(stored: &str) -> Result<StoredValue, TestError> {
    let (variant, text) = stored.split_once(' ').unwrap_or((stored, ""));
    Ok(match variant {
        "null" => StoredValue::Null,
        "integer" => StoredValue::Integer(text.parse()?),
        "text" => StoredValue::Text(text.to_owned()),
        "scalar" => StoredValue::Scalar(text.to_owned()),
        "text-list" if text.is_empty() => StoredValue::TextList(Vec::new()),
        "text-list" => {
            StoredValue::TextList(text.split('|').map(str::to_owned).collect())
        }
        "list" => StoredValue::Structure(StructureKind::List),
        "mapping" => StoredValue::Structure(StructureKind::Mapping),
        _ => return Err(format!("no stored value is named {stored}").into()),
    })
}

fn translated(yaml: &str) -> Result<StoredValue, TestError> {
    let document = format!("---\nvalue: {yaml}\n---\n");
    let FrontmatterState::Parsed(mapping) =
        corpus_adapters::document::parse(document.as_bytes()).state
    else {
        return Err(format!("{yaml} did not parse").into());
    };
    let value = mapping.get("value").ok_or("the value is stored")?;
    Ok(StoredValue::from(value))
}

#[test]
fn every_stored_value_row_translates_as_its_table_says() -> Result<(), TestError>
{
    let rows = rows()?;
    assert_eq!(
        rows.len(),
        STORED_VALUE_ROWS,
        "the table lost or gained rows"
    );
    for row in rows {
        assert_eq!(
            translated(&row.yaml)?,
            expected(&row.stored)?,
            "{}",
            row.yaml
        );
    }
    Ok(())
}

fn parsed(document: &str) -> FrontmatterState {
    corpus_adapters::document::parse(document.as_bytes()).state
}

#[test]
fn a_member_of_parsed_frontmatter_reads_each_key_and_a_missing_key_as_absent() {
    let state = parsed(
        "---\nkind: \"report\"\nstatus: \"complete\"\nrounds_covered: 2\n\
         question: \"What does caching cost?\"\n---\n\n# A report\n",
    );

    let member = Member::of("reports/what-does-caching-cost.md", &state);

    assert_eq!(member.path, "reports/what-does-caching-cost.md");
    assert_eq!(
        member.frontmatter,
        Frontmatter::Parsed(Box::new(Fields {
            kind: Some("report".to_owned()),
            status: Some("complete".to_owned()),
            rounds_covered: StoredCount::Count(2),
            question: Some("What does caching cost?".to_owned()),
            ..Fields::default()
        }))
    );
}
