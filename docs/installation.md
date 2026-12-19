# Choose an installation

## Run directly from a checkout

Use Python 3.12 and uv in PowerShell. With a clone of this repository, follow the [quick start](../README.md#quick-start) without adding a marketplace. The [CLI](../plugins/plugin-oci-functions/scripts/functions.py) locates its template relative to its own path. Keep Function projects in a separate workspace.

The scaffold uses the [Python FDK](https://github.com/fnproject/fdk-python) and the [OCI Functions runtime](https://docs.oracle.com/en-us/iaas/Content/Functions/Tasks/functionssupportedlanguageversions.htm). The first dependency sync needs packages from an index or a local cache. Docker with Buildx is required only for the image workflow. The optional OCI CLI supports [read-only diagnostics and registry queries](operations.md).

## Install from OCI Local

If OCI Local is configured, check its catalog and install this plugin only if it is missing. Verify that `plugin-oci-functions` is both installed and enabled.

```powershell
codex plugin list --marketplace oci-local --available --json
codex plugin add plugin-oci-functions@oci-local --json
codex plugin list --marketplace oci-local --json
```

## Standalone alternative

Only use this alternative on machines without OCI Local. From a dedicated clone, activate the standalone template once. Keep the clone in place while the catalog is registered. The generated file is ignored by Git so a normal checkout does not register a second catalog.

```powershell
$catalog = './.agents/plugins/marketplace.json'
if (Test-Path -LiteralPath $catalog) { throw 'An active local catalog already exists.' }
Copy-Item -LiteralPath ./.agents/plugins/marketplace.standalone.json -Destination $catalog -ErrorAction Stop
codex plugin marketplace add . --json
if ($LASTEXITCODE) { throw 'Marketplace registration failed.' }
codex plugin add plugin-oci-functions@oci-functions-local --json
codex plugin list --marketplace oci-functions-local --json
```

## Use the installed plugin

In Codex, select **OCI Functions Workbench** and specify your Function project directory. For example, ask it to create an example Python Function in a new directory, run the two project tests and invoke the included synthetic event locally. The [skill](../plugins/plugin-oci-functions/skills/oci-functions/SKILL.md) resolves the packaged CLI. Creating a local project requires filesystem write access. Publishing an image or running a deployment requires separate approval.

## Package assets

The [manifest](../plugins/plugin-oci-functions/plugin.json) and [compatibility manifest](../plugins/plugin-oci-functions/.codex-plugin/plugin.json) reference the same red and white OCI Local artwork in [icon.png](../plugins/plugin-oci-functions/assets/icon.png). The [vector source](../plugins/plugin-oci-functions/assets/icon.svg) remains with the package. The unused Lucide Braces icon retains its [provenance](../plugins/plugin-oci-functions/assets/vendor/icons-manifest.json) and [license](../plugins/plugin-oci-functions/assets/vendor/licenses/lucide-LICENSE.txt). Package layout and dependency setup follow the [AIDP workbench conventions](https://github.com/jgangini/codex-plugin-oci-aidp-migration-workbench/tree/126119423e91e97ffb2c6649cda262f146b15900).
