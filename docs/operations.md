# Prepare a release and trace an invocation

Start with a Function project and the PowerShell variables in the [quick start](../README.md#quick-start). The [local image check](testing.md#test-the-built-image) and a regional registry lookup answer different questions. Run the image check before publishing.

## Keep the image dependencies in sync

The scaffold [Dockerfile](../plugins/plugin-oci-functions/templates/function/Dockerfile) installs a hash-checked runtime export. After editing dependencies, run the following in the Function project and review both files before committing them.

```powershell
Push-Location $fnRoot
try {
    uv lock
    if ($LASTEXITCODE) { throw 'Lock failed.' }
    uv export --locked --no-dev --no-emit-project --no-header --format requirements-txt --output-file requirements.txt
} finally { Pop-Location }
```

The build checks the marked runtime export and recognizes the original unmarked 0.1.2 scaffold recipe. Custom Dockerfiles without the marker manage their own exports. The [Docker allowlist](../plugins/plugin-oci-functions/templates/function/.dockerignore) includes the handler, application directory, Dockerfile and requirements. Review new files under `app/` before building. Keep credentials and test fixtures out of the image.

## Read OCI resources

Use a profile authorized to read the target resources. Keep the config and signing key outside the package and image. Set `$config` to the local config file path, `$ociProfile` to its profile name, `$region` to the service region and `$compartment` to the compartment's Oracle Cloud Identifier (OCID). Use a project-local OCI CLI with the optional dependency group, or an existing OCI CLI on the system path. The project-local executable takes precedence.

```powershell
uv run --no-project --python 3.12 python $cli bootstrap --root $fnRoot --with-oci
uv run --no-project --python 3.12 python $cli doctor --root $fnRoot --live --region $region --config-file $config --profile $ociProfile --compartment $compartment
```

A successful live check includes `compartment_state`. The call reads the compartment only. Registry and log access depend on separate permissions.

## Identify a published image

When publication is authorized, authenticate to the selected Oracle Cloud Infrastructure Registry (OCIR) through Docker's credential store. Push the tested image with its versioned regional tag using `docker push` and record the returned manifest digest. Use that registry digest in `$digest`. The local image ID serves a different purpose in the [smoke test](architecture.md#what-the-image-test-proves).

Set `$repository` to the repository name within OCIR, without the registry host or the namespace, and `$tag` to the published version tag. The CLI rejects `latest`.

```powershell
uv run --no-project --python 3.12 python $cli release-inputs --root $fnRoot --region $region --config-file $config --profile $ociProfile --compartment $compartment --repository $repository --tag $tag --digest $digest
```

The [registry lookup](../plugins/plugin-oci-functions/scripts/cloud.py) requests available images for that compartment, repository, tag and digest. It requires exactly one match. On success, pass `function_image_ocid` and `function_image_digest` to the project's versioned Deploy Studio inputs. Review and apply any infrastructure changes separately.

## Find an invocation

Set `$logGroup`, `$logId` and `$function` to the corresponding OCIDs, and `$requestId` to the invocation request ID. The request ID differs from the application event ID in the tutorial.

```powershell
uv run --no-project --python 3.12 python $cli logs --root $fnRoot --region $region --config-file $config --profile $ociProfile --compartment $compartment --log-group $logGroup --log-id $logId --function $function --request-id $requestId
```

The query covers the previous 60 minutes and requests up to 100 entries. The output lists timestamps, entry IDs, stream names and request IDs. An empty list can also mean the request is outside that window or belongs to another region or log.
