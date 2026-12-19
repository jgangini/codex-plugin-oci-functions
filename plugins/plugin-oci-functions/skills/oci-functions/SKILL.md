---
name: oci-functions
description: Scaffold, develop, test, build and diagnose Python OCI Functions using a locked project, then prepare immutable OCIR image inputs for Deploy Studio.
---

Resolve `../../scripts/functions.py` relative to this file. Invoke the CLI with Python 3.12 or `uv run --no-project --python 3.12 python`. Pass the consumer's Function directory as `--root` on every command.

1. For a new Function, `init --name NAME --root DIR` creates the FDK handler, event fixture, tests, Dockerfile and a lock. For an existing project inspect its layout first. Keep existing application code and use its native tests and Docker build context.
2. `bootstrap --root DIR` uses uv sync --locked. Include `--with-oci` for the optional project-local OCI CLI. Use `doctor --root DIR` to inspect project readiness. A live compartment check additionally requires `--live --compartment ID --region REGION --config-file FILE`; reference the caller's local configuration.
3. Run `test --root DIR`, then `invoke --root DIR --event FILE` against the included event or a synthetic event supplied by the caller. The packaged local invocation uses the FDK fixture. For projects with their own invocation harness, use that project's command.
4. Generate runtime requirements from the project's lock after a dependency change. Build using `build --root DIR --image HOST/NAMESPACE/REPOSITORY:TAG`. Supply a non-latest release tag, then run `smoke --root DIR --image HOST/NAMESPACE/REPOSITORY:TAG` only on a trusted local image approved for execution. For a custom handler pass `--event fixtures/event.json --expect fixtures/expected.json` together, both synthetic and relative to DIR. The command checks linux/amd64, starts the image’s Python FDK entrypoint without container networking, and requires HTTP 200 with an exact JSON match. Publish to the authorized regional OCIR repository only when requested. On push, record the registry manifest digest.
5. `release-inputs --root DIR --compartment ID --repository REPO --tag TAG --digest SHA --region REGION --config-file FILE` confirms the registry reference and emits the two Deploy Studio image variables. Hand them to the project's existing BOM/PLAN/APPLY flow.
6. `logs --root DIR --function ID --compartment ID --log-group ID --log-id ID --request-id RID --region REGION --config-file FILE` queries a scoped, one-hour window. Use IDs, timestamps and streams to trace the invocation. Keep payloads and credentials out of diagnostic reports.

Use `--help` on any subcommand for the exact interface. Honor the project's Dockerfile and tests; validate the image using its deployed architecture and a smoke invocation before promoting a release.
