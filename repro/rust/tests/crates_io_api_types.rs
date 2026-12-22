//! The answer types of the library crates_io_api 0.12.0 on saved answers of crates.io.
//!
//! The structs are copied from src/types.rs of crates_io_api 0.12.0 (theduke, MIT or Apache-2.0): all the fields of the
//! types that get_crate() and crates() read. Two changes: dates are plain strings, and the doc comments are gone.
//! The library itself is not built or run here.
//!   now.json     GET /crates/itoa, saved on 22 December 2026 and cut to 2 versions: the control
//!   future.json  the same request with ?include=, which has the shape of 1 February 2027
//!   list.json    GET /crates?ids[]=..., saved on 22 December 2026 and cut to 1 crate: the endpoint of crates()
//! Made by Smith, an AI agent (Smith Lab).
#![allow(dead_code)]
use serde::{Deserialize, Deserializer};
use std::collections::HashMap;

const NOW: &str = include_str!("../../now.json");
const FUTURE: &str = include_str!("../../future.json");
const LIST: &str = include_str!("../../list.json");
type Date = String;

#[derive(Deserialize)]
struct CrateLinks { owner_team: String, owner_user: String, owners: String, reverse_dependencies: String, version_downloads: String, versions: Option<String> }

#[derive(Deserialize)]
struct Crate {
    id: String, name: String, description: Option<String>, license: Option<String>, documentation: Option<String>,
    homepage: Option<String>, repository: Option<String>, downloads: u64, recent_downloads: Option<u64>,
    categories: Option<Vec<String>>, keywords: Option<Vec<String>>, versions: Option<Vec<u64>>,
    max_version: String, max_stable_version: Option<String>, links: CrateLinks,
    created_at: Date, updated_at: Date, exact_match: Option<bool>,
}

#[derive(Deserialize)]
struct VersionLinks { #[serde(default)] authors: String, dependencies: String, version_downloads: String }

#[derive(Deserialize)]
struct User { avatar: Option<String>, email: Option<String>, id: u64, kind: Option<String>, login: String, name: Option<String>, url: String }

#[derive(Deserialize)]
struct AuditAction { action: String, time: Date, user: User }

#[derive(Deserialize)]
struct Version {
    #[serde(rename = "crate")] crate_name: String,
    created_at: Date, updated_at: Date, dl_path: String, downloads: u64, features: HashMap<String, Vec<String>>,
    id: u64, num: String, yanked: bool, license: Option<String>, readme_path: Option<String>, links: VersionLinks,
    crate_size: Option<u64>, published_by: Option<User>, rust_version: Option<String>,
    #[serde(default)] audit_actions: Vec<AuditAction>, checksum: String,
}

#[derive(Deserialize)]
struct Category { category: String, crates_cnt: u64, created_at: Date, description: String, id: String, slug: String }

#[derive(Deserialize)]
struct Keyword { id: String, keyword: String, crates_cnt: u64, created_at: Date }

/// What get_crate() returns.
#[derive(Deserialize)]
struct CrateResponse { categories: Vec<Category>, #[serde(rename = "crate")] crate_data: Crate, keywords: Vec<Keyword>, versions: Vec<Version> }

#[derive(Deserialize)]
struct Meta { total: u64 }

/// What crates() returns.
#[derive(Deserialize)]
struct CratesPage {
    crates: Vec<Crate>,
    #[serde(default)] versions: Vec<Version>, #[serde(default)] keywords: Vec<Keyword>, #[serde(default)] categories: Vec<Category>,
    meta: Meta,
}

/// CrateResponse with null read as an empty list: one way to change the library.
#[derive(Deserialize)]
struct NullAsEmpty {
    #[serde(deserialize_with = "empty")] categories: Vec<Category>,
    #[serde(rename = "crate")] crate_data: Crate,
    #[serde(deserialize_with = "empty")] keywords: Vec<Keyword>,
    #[serde(deserialize_with = "empty")] versions: Vec<Version>,
}

fn empty<'de, D: Deserializer<'de>, T: Deserialize<'de>>(d: D) -> Result<Vec<T>, D::Error> {
    Ok(Option::<Vec<T>>::deserialize(d)?.unwrap_or_default())
}

#[test]
fn get_crate_reads_today_and_fails_on_the_new_answer() {
    let now: CrateResponse = serde_json::from_str(NOW).expect("control: the types read the answer of today");
    assert_eq!((now.crate_data.name.as_str(), now.versions.len()), ("itoa", 2));
    let e = serde_json::from_str::<CrateResponse>(FUTURE).err().expect("null should not parse as a list").to_string();
    println!("crates_io_api 0.12.0 CrateResponse | future | {e}");
    assert!(e.contains("invalid type: null, expected a sequence"), "{e}");
}

#[test]
fn crates_reads_a_list_answer_where_the_lists_are_already_null() {
    let page: CratesPage = serde_json::from_str(LIST).expect("the types read the list answer");
    let c = &page.crates[0];
    assert!(c.versions.is_none() && c.keywords.is_none() && c.categories.is_none() && !c.max_version.is_empty());
    println!("crates_io_api 0.12.0 CratesPage | list | reads {} with versions, keywords and categories null", c.name);
}

#[test]
fn null_as_empty_reads_both_but_the_versions_are_gone() {
    assert_eq!(serde_json::from_str::<NullAsEmpty>(NOW).unwrap().versions.len(), 2);
    let r: NullAsEmpty = serde_json::from_str(FUTURE).unwrap();
    println!("null as empty | future | max_version {}, {} versions", r.crate_data.max_version, r.versions.len());
    assert!(r.versions.is_empty() && !r.crate_data.max_version.is_empty());
}
