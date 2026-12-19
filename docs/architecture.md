# Architecture

OCI Functions Workbench runs on the developer's machine. The Codex [skill](../plugins/plugin-oci-functions/skills/oci-functions/SKILL.md) and the direct command line both use [functions.py](../plugins/plugin-oci-functions/scripts/functions.py). Each command takes a Function project directory through `--root`. An application can continue using the generated handler, tests and dependency lock independently of the plugin.

## From project to image

| Stage | Input and result | Where it runs |
| --- | --- | --- |
| `init` | Copies the [template](../plugins/plugin-oci-functions/templates/function/) and substitutes the function name in `func.yaml`. A conflicting file stops initialization before copying. | [Project commands](../plugins/plugin-oci-functions/scripts/projects.py) resolve template paths relative to the plugin and write into the selected project. |
| `bootstrap` | Synchronizes packages using `uv.lock`. The optional `--with-oci` group adds the OCI CLI. | uv creates or updates the project's environment. |
| `test` and `invoke` | Exercise [func.py](../plugins/plugin-oci-functions/templates/function/func.py) with the FDK test fixture. The sample delegates the decision to [app/events.py](../plugins/plugin-oci-functions/templates/function/app/events.py). | The project's Python interpreter runs the handler without a container. An object carries one OCI event ID. An array carries a nonempty Streaming batch. The handler returns aggregate counts only after every record passes validation. |
| `build` | Compares the generated runtime requirements with the lock, then builds a tagged Linux AMD64 image. | Docker Buildx loads the result into the local engine. Custom Dockerfiles can supply their own dependency workflow. |

## What the image test proves

[![The smoke command checks a local image, runs the FDK in an isolated container and verifies the returned status and JSON.](assets/fdk.png)](assets/fdk.png)

[Open the vector diagram](assets/fdk.svg) or [download the interactive diagram](assets/fdk.html) and open it in a browser to explore the components and their notes. The viewer includes the Archify and font notices.

Follow the solid arrows from `smoke` to the response check. The dashed arrow carries the outcome back to the command. A handler that passes the local fixture can still fail here if the image is missing an import or declares the wrong entrypoint.

1. The [host command](../plugins/plugin-oci-functions/scripts/projects.py) inspects the tagged image. It checks the image ID, the `linux/amd64` platform and the three-part Python FDK entrypoint. An incompatible image stops the check before execution.
2. Docker starts Python by image ID with pulling and container networking disabled. The command supplies the [probe](../plugins/plugin-oci-functions/scripts/fdk_socket_smoke.py) and sends the entrypoint, event and expected response through standard input. The host project directory stays outside the container.
3. The probe starts the image's FDK process, connects to its Unix socket and sends `POST /call`. It requires HTTP 200 and an exact JSON match. Object key order may differ. Additional fields, missing fields and changed list ordering fail the check.
4. The probe terminates the FDK process and Docker removes the test container. A failed check returns a nonzero exit status. The image remains local.

The diagram covers local verification only. A passing check leaves registry publication and infrastructure changes to the operator. The optional [cloud commands](../plugins/plugin-oci-functions/scripts/cloud.py) read compartment status, registry records or invocation metadata through the OCI CLI. See [Operations](operations.md) for access requirements and the handoff to Deploy Studio.
