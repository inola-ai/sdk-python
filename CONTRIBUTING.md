# Contributing

We are not accepting pull requests at this moment, but we plan to move to a public development model in the future!

Issues are welcome.

## Wire models

`src/inola_sdk/_schemas/api.py` is generated from `openapi/openapi.yaml`, a copy of the published Inola OpenAPI
document. After an API change, run `scripts/codegen.sh` to fetch the spec and regenerate; `tests/test_schema_drift.py`
then shows which public types must follow. CI regenerates from the committed spec and fails on any difference.
System One types the spec does not describe live in `src/inola_sdk/_schemas/system_one.py`.
