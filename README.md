# Demo FastAPI CRUD

This API stores items in memory. Run one Uvicorn worker and one replica per deployment. Each process has its own store, so ECS and EKS have separate data when both are deployed. Restarts and deployments clear the store, and replacing the single replica can briefly interrupt requests.

## Run locally

Run these PowerShell commands from the repository root. Docker and Jenkins use Python 3.13. The Windows setup has also been tested with Python 3.15.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

The commands call pip through the virtual environment's Python, so they work in PowerShell even when `pip` is missing from `PATH`. Use these commands to install the test dependencies and run the suite.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

On Linux or macOS, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

Open [Swagger UI](http://localhost:8000/docs) to try the API. An item has a generated UUID, a required name of up to 100 characters, and an optional description. For example, send `{"name":"Notebook","description":"Lined"}` to `POST /items`.

| Method | Path | Result |
| --- | --- | --- |
| GET | `/healthz` | Health check |
| POST | `/items` | Create an item (201) |
| GET | `/items` | List items |
| GET | `/items/{id}` | Get one item |
| PUT | `/items/{id}` | Replace the name and description |
| DELETE | `/items/{id}` | Delete an item (204) |

A valid UUID with no matching item returns 404. Invalid UUIDs and invalid request bodies return 422.

## Docker

```sh
docker build -t demo-fastapi:local .
docker run --rm -p 127.0.0.1:8000:8000 demo-fastapi:local
```

## Local Kubernetes

With [kind](https://kind.sigs.k8s.io/docs/user/quick-start/) and `kubectl` installed, load the Docker image built above and deploy it.

```sh
kind create cluster --name demo-fastapi
kind load docker-image demo-fastapi:local --name demo-fastapi
kubectl --context kind-demo-fastapi apply -f k8s/
kubectl --context kind-demo-fastapi rollout status deployment/demo-fastapi --timeout=5m
kubectl --context kind-demo-fastapi port-forward service/demo-fastapi 8000:8000
```

Open [Swagger UI](http://localhost:8000/docs) while port-forwarding is running. Use `kind delete cluster --name demo-fastapi` to remove this local cluster.

## AWS prerequisites

Use an existing AWS account and an ECR repository in the deployment region. Create the repository once if needed.

```sh
aws ecr create-repository --repository-name demo-fastapi --region ap-south-1 --image-tag-mutability IMMUTABLE
```

- **ECS** uses an existing ECS cluster, subnets and security groups in the same VPC, and an ECS task execution role trusted by `ecs-tasks.amazonaws.com`. The execution role needs ECR pull and CloudWatch Logs permissions, as provided by `AmazonECSTaskExecutionRolePolicy`. The CloudFormation stack creates the Fargate service, task definition and log group. With private subnets, provide outbound access to ECR and CloudWatch Logs through NAT or the required VPC endpoints. [ECS Fargate networking](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html)
- **EKS** uses an existing cluster with Linux amd64 worker nodes. The nodes need ECR pull permissions. Give the Jenkins AWS identity access to the Kubernetes API and permission to create, read and update Deployments and Services in the selected namespace, plus permission to watch Deployments for rollout status. Create the namespace first if using a custom one. [EKS cluster access](https://docs.aws.amazon.com/eks/latest/userguide/creating-access-entries.html) · [EKS node role](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html)

## Jenkins CI/CD

Create a **Pipeline** job with **Pipeline script from SCM** and point it to this repository's `Jenkinsfile`. Provide a Linux amd64 agent labeled `linux-docker` with Git, Bash, Python 3.13 available as `python3`, and Docker. For AWS deployment, also provide AWS CLI v2 and, for EKS, `kubectl` compatible with the cluster. [Jenkins Pipeline syntax](https://www.jenkins.io/doc/book/pipeline/syntax/)

For deploys, set these environment variables on the Jenkins agent or job.

| Target | Variables |
| --- | --- |
| ECS or EKS | `AWS_REGION`, `ECR_REPOSITORY` (for example, `demo-fastapi`) |
| ECS | `ECS_STACK_NAME`, `ECS_CLUSTER`, `ECS_EXECUTION_ROLE_ARN`, `ECS_SUBNETS` and `ECS_SECURITY_GROUPS` (comma-separated IDs). `ECS_ASSIGN_PUBLIC_IP` defaults to `DISABLED`. |
| EKS | `EKS_CLUSTER` and optionally `K8S_NAMESPACE` (defaults to `default`) |

Use the agent's IAM role or inject AWS credentials through Jenkins. The AWS identity needs ECR repository access and push permissions. For ECS, it also needs CloudFormation deployment permissions, permissions to manage the ECS and Logs resources in the template, and `iam:PassRole` for the task execution role. For EKS, it needs `eks:DescribeCluster` and the cluster access described above. [ECR registry authentication](https://docs.aws.amazon.com/AmazonECR/latest/userguide/registry_auth.html) · [EKS kubeconfig](https://docs.aws.amazon.com/eks/latest/userguide/create-kubeconfig.html)

Run the job once to register its parameter. Then choose **Build with Parameters** and set `DEPLOY_TARGET` to `none` for CI, `ecs`, `eks`, or `both`. Every run tests the API, builds the image, and waits for its health check. Deployment runs push the tested image to ECR and deploy its digest. Each deploy stage waits for its target to finish updating.

### Reach the deployed API

- **ECS.** Find the service name in the CloudFormation stack outputs, then open its running task in the ECS console. With public subnets and `ECS_ASSIGN_PUBLIC_IP=ENABLED`, use `http://<task-public-ip>:8000/docs` and limit security group ingress on TCP 8000 to your IP. The task IP can change on replacement. For private subnets, use the task's private IP from a client with VPC access.
- **EKS.** Connect `kubectl` to the cluster, then forward the service port. Replace the namespace if you configured a different one.

```sh
aws eks update-kubeconfig --region "$AWS_REGION" --name "$EKS_CLUSTER"
kubectl -n default port-forward service/demo-fastapi 8000:8000
```

The API is unauthenticated and intended for a demo. Keep it on localhost or restrict network access.

### Deploy an existing image manually

With the same environment variables set in Bash, pass a published image URI or digest to the deployment script. The Kubernetes script uses your current `kubectl` context and works with EKS or another Kubernetes cluster that can pull the image.

```bash
bash scripts/deploy-ecs.sh "$IMAGE"
bash scripts/deploy-kubernetes.sh "$IMAGE" "${K8S_NAMESPACE:-default}"
```
