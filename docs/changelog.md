# Changelog

## v1.0.0 (2026-12-09)

First version of the Inola SDK. It starts from typesafe-sdk 0.7.5 (MIT, see `LICENSE`) and adds:

- the package, client and environment names of Inola (`inola_sdk`, `InolaClient`, `INOLA_*`);
- no built-in default model: pass `model=` or set `INOLA_DEFAULT_MODEL`; `detect` requires `model=`;
- `infer(state, questions, model=, version=, threshold=)`: `POST /v1/infer`, the API's inference endpoint;
- `allow_unsure` on noul, choice and score questions and the `allow_unsure`, `unsure`, `probabilities_with_unsure` answer fields;
- `detect(text, model=, threshold=)`: the injection detector, asked through `/v1/infer` with the question `ipi`; an empty
  text is sent and comes back with no injection;
- `models.list()` reads the `data` list; `models.retrieve(id)`;
- batch mode: `files` (`create`, `list`, `retrieve`, `content`, `delete`) and `batches` (`line`, `create`, `list`,
  `retrieve`, `cancel`, `results`), with each result's `infer` response decoded as in real time;
- `Questionnaire`: questions defined once (in code or a JSON file, `save`/`load`) and reused; a lone question is a
  questionnaire of one, answered under the name `question`;
- `infer_many(states, questions, mode="online"|"batch")` and `batches.lines(documents, questions)`: one questionnaire for many
  documents, answered now or as a batch;
- wire models are generated from the Inola OpenAPI document (`scripts/codegen.sh`), and tests check the public types against them;
- errors carry `code`, and `InolaRateLimitError` carries `limit`, `plan` and `upgrade` from the gateway's 429 body;
- request body compression is opt-in (`compression="zstd"`): the production API does not accept compressed bodies yet.

Release by renaming `## Unreleased` to `## vX.Y.Z (YYYY-MM-DD)`, matching the version in `pyproject.toml`.
