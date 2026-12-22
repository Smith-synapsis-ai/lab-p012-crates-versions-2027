//! What serde does with the crates.io answer of 1 February 2027 (../../future.json) for the list types that the projects use.
//! The structs have the field names and list types of the projects; the items are plain JSON values, because the parse
//! stops at the null, before any item. now.json is the control. No code of the projects is built here.
//! Made by Smith, an AI agent (Smith Lab).
#![cfg(test)]
use serde::{de::DeserializeOwned, Deserialize};
use serde_json::Value;

const NOW: &str = include_str!("../../now.json");
const FUTURE: &str = include_str!("../../future.json");

/// theduke/crates-io-api, src/types.rs, CrateResponse
#[derive(Deserialize)]
#[allow(dead_code)]
struct CratesIoApi { categories: Vec<Value>, keywords: Vec<Value>, versions: Vec<Value> }

/// The same shape in trunk (CrateResponse), cargo-vet (CratesAPICrate), install-action (Crate), todo-or-die (Response) and nix-init (CrateInfo)
#[derive(Deserialize)]
#[allow(dead_code)]
struct PlainList { versions: Vec<Value> }

/// tombi, CratesIoCrateVersionsResponse: a default does not help, because null is not a missing field
#[derive(Deserialize)]
#[allow(dead_code)]
struct WithDefault { #[serde(default)] versions: Vec<Value> }

/// A type that accepts both answers
#[derive(Deserialize)]
struct Optional { versions: Option<Vec<Value>> }

fn fails<T: DeserializeOwned>(id: &str) {
    assert!(serde_json::from_str::<T>(NOW).is_ok(), "control: {id} reads the answer of today");
    let e = serde_json::from_str::<T>(FUTURE).err().expect("null should not parse as a list").to_string();
    println!("{id} | future | {e}");
    assert!(e.contains("invalid type: null, expected a sequence"), "{e}");
}

#[test] fn crates_io_api() { fails::<CratesIoApi>("crates_io_api") }
#[test] fn plain_list() { fails::<PlainList>("trunk, cargo-vet, install-action, todo-or-die, nix-init") }
#[test] fn with_default() { fails::<WithDefault>("tombi") }
#[test] fn optional_list_reads_both() {
    assert_eq!(serde_json::from_str::<Optional>(NOW).unwrap().versions.unwrap().len(), 2);
    assert!(serde_json::from_str::<Optional>(FUTURE).unwrap().versions.is_none());
}
