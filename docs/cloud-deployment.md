# IBM Code Engine deployment

These instructions package and deploy the implementation. They are not PR2 or report deliverables. A logged-in IBM Cloud account, a selected Code Engine project, container registry permissions, and a real imported price snapshot are required. The current laptop does not have IBM CLI configured, so cloud execution has not been verified here.

## Build and publish images

First import `data/private/prices.csv` as described in the README. The CSV and matching manifest are embedded in the backend image. Keep that image in a private registry where your data access permits. The provider key is never needed in a running container.

Build images for your target platform, replacing the registry paths with your own:

```sh
docker buildx build --platform linux/amd64 -f deploy/backend.Dockerfile \
  -t YOUR_REGISTRY/portfolio-backend:1 --push .
docker buildx build --platform linux/amd64 \
  -t YOUR_REGISTRY/portfolio-consumer:1 --push frontend
```

All five analytical deployments may use the same backend image with different `COMPONENT` variables. They remain independent processes and deployments. The image also supports `COMPONENT=registry`.

## Deploy to a selected project

Install the official [IBM Cloud CLI and Code Engine plugin](https://cloud.ibm.com/docs/codeengine?topic=codeengine-install-cli), authenticate normally, and select your project. Configure image-pull access for your private registry according to your IBM account. Copy `deploy/databases.env.example` to the ignored project-root `.env.databases` and supply durable PostgreSQL URLs for each registry and the analytical services. Cloud deployment now refuses to apply without them, because a container-local database does not survive replacement. See [durable recovery](recovery.md). Do not place account credentials in this repository.

The deployment script uses a new prefix and creates new resources. For private images, pass the name of the existing Code Engine image-pull secret with `--registry-secret`. Omit this option for public images. Inspect the dry run first:

```sh
python3 deploy/ibm_code_engine.py \
  --backend-image YOUR_REGISTRY/portfolio-backend:1 \
  --frontend-image YOUR_REGISTRY/portfolio-consumer:1 \
  --registry-secret YOUR_IMAGE_PULL_SECRET_NAME
```

To execute those actions in your selected project, add `--apply`. This starts eight applications and uses cloud resources. It creates private per-component state secrets containing the registry token and database URL, creates components, gets their public URLs, and updates registration and CORS settings. It does not create an IBM account/project, accept service terms, grant image-pull permissions, or purchase resources. Use a fresh `--prefix` if names already exist; it intentionally fails instead of replacing an existing deployment.

The script fixes registries at one instance and uses two S3 instances behind Code Engine's application URL. Other components have one warm instance. This avoids scale-to-zero interrupting lease publication. The defaults are 0.5 CPU and 1 GiB per instance; benchmark these against the workbook targets instead of assuming they pass. Warm instances incur cost while idle.

## Configure and verify health

`GET /health` is available on every backend component and `GET /api/health` on the consumer. Configure Code Engine readiness/liveness probes to these endpoints. Docker health checks are also supplied but do not by themselves configure the platform's readiness policy.

Verify each component, confirm the browser's CORS origin equals the deployed consumer URL, then check the consumer directory. Service metadata URLs must be public HTTPS application URLs. Registries accept only authenticated writes, while reads remain public.

Run load checks from the same client location before and after changing S3 instance counts:

```sh
.venv/bin/python tools/verify_deployment.py --consumer YOUR_CONSUMER_URL \
  --label "IBM Code Engine; S3 two instances; 0.5 CPU and 1Gi per instance" \
  --output test-results/cloud-two-instances.json
```

Record both one-instance and two-instance S3 runs and compare unrounded outputs and exact drawdown dates. Changing S3 count must not change the dataset snapshot or calculations.

## Failure and lifecycle exercises

1. Confirm all five services appear and each accepts a valid request directly.
2. Stop/deprovision one analytical application while sending requests to the others. Verify graceful removal or lease expiry and continued successful calculations.
3. Restore that application and confirm automatic registration.
4. Stop the primary registry. Confirm the consumer reports backup use and discovery still works.
5. While the primary is down, add/remove a service; confirm backup results change.
6. Restart the primary and confirm live services repopulate it. Confirm removed instances do not reappear after their leases expire.
7. Restart/redeploy S5 without restarting any other application; time build start to successful registration and first valid request. Record the workbook's ten-minute target and requests to other services during deployment.

The provided automated tests cover these mechanisms with local test servers, but do not replace operational evidence from your cloud deployment. Availability guarantees depend on the platform and configured failure domains; two application names alone do not prove independent regional outages are tolerated.

References: [Code Engine CLI](https://cloud.ibm.com/docs/codeengine?topic=codeengine-cli), [secrets](https://cloud.ibm.com/docs/codeengine?topic=codeengine-secret), [scaling](https://cloud.ibm.com/docs/codeengine?topic=codeengine-app-scale), [Flask production deployment](https://flask.palletsprojects.com/en/stable/deploying/).
