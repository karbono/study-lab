# Namespaces and Pods

**What it is:** In Kubernetes, a Pod is the smallest deployable unit and wraps one or more tightly coupled containers that share an IP address, network namespace, localhost interface, and mounted storage volumes. A Namespace is a logical boundary inside the cluster that separates resource names, quotas, default policies, and access rules between teams, projects, or practice exercises.

**Why:** Keeping every workload inside `default` quickly blurs experiments, production services, and unrelated configs into one crowded list. Placing each exercise or team inside its own Namespace prevents name collisions, sharpens role-based permissions, and lets you remove an entire lab cleanly by deleting a single object. On single-node k3s you have a lightweight, full-featured cluster where `kubectl` connects via your learner kubeconfig without requiring root privileges for daily cluster operations.

**How:** Describe resources declaratively in YAML files under your practice directory and apply them with `kubectl apply -f`. When one file defines the Namespace first and the Pod second separated by `---`, execution order stays unambiguous and re-applying the manifest becomes harmless when nothing changed. Test Pods built from tiny images such as `busybox:1.36` need a long-lived foreground process (for example printing a banner and running `sleep 3600`), because a container terminates the moment its primary process exits. Attach clear labels such as `app: name` from the beginning so Services, selectors, and `kubectl` filters can find the Pod reliably later.

**Common mistakes:** The most frequent error is creating a Pod without specifying `metadata.namespace` and then searching inside another namespace wondering where it went. Forgetting the `---` document separator between two YAML resources merges them so the second object silently overwrites fields of the first. Relying purely on imperative `kubectl run` commands also leaves no reproducible file behind when someone deletes the Pod or wants to review what changed.

**How to check it:** List namespaces first to confirm the boundary exists, then query Pods filtered by namespace and label selector. Once `READY` displays `1/1` and `STATUS` reads `Running`, the container started cleanly without immediate restarts. When something stalls during image pull, volume setup, or scheduling, run `kubectl describe pod` to inspect the full event timeline and pinpoint the blocking condition.

## Example: Namespaces and Pods

Create a namespace and a minimal labeled Pod, then wait until it becomes Ready.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-basics
---
apiVersion: v1
kind: Pod
metadata:
  name: ping-pod
  namespace: demo-basics
  labels:
    app: ping
spec:
  containers:
    - name: ping
      image: busybox:1.36
      command: ["sh", "-c", "echo ready && sleep 3600"]
```

```sh
kubectl apply -f pod.yaml
kubectl -n demo-basics get pod -l app=ping
kubectl -n demo-basics wait --for=condition=Ready pod/ping-pod --timeout=120s
```

# Deployments and replicas

**What it is:** A Deployment is a higher-level controller that owns ReplicaSets and maintains a desired count of identical Pods across the cluster. Rather than manually starting and tracking each Pod, you declare the target image, ports, labels, and replica count, and Kubernetes continuously reconciles live state to match your specification.

**Why:** With restartPolicy: Always, kubelet restarts containers that exit. Replacing a deleted Pod or recovering from loss of the node requires a controller. Deployments provide automatic self-healing, fast horizontal scaling, and gradual rolling updates that replace old replicas only after new ones pass checks. They also store revision history so you can roll back in seconds if a newly deployed image introduces a regression. For real workloads—even those running a single replica—a Deployment is the standard building block.

**How:** Three fields must align in every Deployment: `spec.replicas`, `spec.selector.matchLabels`, and `spec.template.metadata.labels`. The selector tells the controller which live Pods it manages, while the template acts as the blueprint used to launch replacements. Whenever you edit the image tag, environment variables, or replica count in YAML and run `kubectl apply -f`, the controller calculates the difference and performs a controlled rollout without dropping the entire service at once. Imperative `kubectl scale` is useful during quick experiments, yet saving the updated count in your YAML manifest keeps version control and cluster reality aligned.

**Common mistakes:** Every pair in `matchLabels` must also be in `template.metadata.labels`; if one is missing, the API server rejects the manifest immediately. The template may carry extra labels. Another classic trap is editing a Pod created by a Deployment and expecting the tweak to survive: the moment the controller replaces that Pod, the original template wins again. Keeping `replicas: 1` for a service expected to stay available during updates also creates short outages whenever that lone Pod restarts. Changing immutable selector fields later requires recreating the Deployment rather than patching it in place.

**How to check it:** Inspect `kubectl get deploy -n namespace`: `READY` should display `N/N` matching your desired replica count, with `UP-TO-DATE` and `AVAILABLE` matching as well. Running `kubectl rollout status deploy/name -n namespace --timeout=120s` blocks until every new replica passes readiness checks and old Pods exit cleanly. If a replica stays stuck, check `kubectl get rs` and `kubectl describe deploy` before guessing or restarting anything.

## Example: Deployments and replicas

Deploy three replicas of a lightweight image and follow the rollout to completion.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo-workloads
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: web
          image: nginx:alpine
          ports:
            - containerPort: 80
```

```sh
kubectl create namespace demo-workloads --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deployment.yaml
kubectl -n demo-workloads get deploy web-demo
kubectl -n demo-workloads rollout status deploy/web-demo --timeout=120s
```

# Services and DNS discovery

**What it is:** A Service gives a stable virtual IP address and internal DNS name to a shifting set of Pods selected by label selectors. Alongside it, Kubernetes continuously maintains an Endpoints object recording the live IP addresses and container ports of every ready Pod backing that Service.

**Why:** Pod IP addresses are ephemeral by design: restarts, rescheduling, scaling events, and rolling updates constantly allocate fresh addresses. Any client configured with a Pod IP directly breaks on the very next update. With a `ClusterIP` Service, internal callers always connect to `name.namespace.svc.cluster.local` (or just `name` inside the same namespace) while k3s forwards traffic cleanly across all healthy replicas.

**How:** Define `kind: Service` with `type: ClusterIP`, a `spec.selector` matching your Pod labels, and a `spec.ports` list. The `port` field is what internal clients dial on the Service virtual IP; `targetPort` is the actual TCP or UDP port listening inside the container. Keeping them separate lets you expose port `8080` to callers while routing internally to port `80` on `nginx:alpine` without altering the web server configuration. Once applied, CoreDNS inside k3s immediately serves the DNS record for the Service across the cluster.

**Common mistakes:** The most common error is a subtle selector typo: Kubernetes accepts the Service cleanly with no warning, yet it never connects to any Pods. Mixing up `port` and `targetPort`, or pointing `targetPort` at a port nothing binds inside the container, yields connection refused errors even when every Pod shows `Running`. Remember also that `ClusterIP` is reachable only from inside the cluster—reaching it from a laptop browser requires `kubectl port-forward`, a `NodePort`, or an Ingress resource.

**How to check it:** Run `kubectl get svc -n namespace` to confirm the Service type, virtual IP, and exposed port, then immediately check `kubectl get endpoints -n namespace svc-name`. Seeing `<none>` indicates the selector matched zero ready Pods; seeing live IPs paired with the wrong port points straight at `targetPort`. From inside the cluster, a short-lived `busybox:1.36` Pod can confirm both DNS resolution and HTTP responses using `wget`.

## Example: Services and DNS discovery

Expose a web Deployment on cluster port 8080 and confirm active Endpoints.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-demo-svc
  namespace: demo-workloads
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - port: 8080
      targetPort: 80
```

```sh
kubectl create namespace demo-workloads --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f service.yaml
kubectl -n demo-workloads get svc web-demo-svc
kubectl -n demo-workloads get endpoints web-demo-svc
```

# ConfigMaps and environment variables

**What it is:** A ConfigMap is a key-value API object storing non-sensitive configuration completely outside your container image. Workloads can consume its entries either as environment variables injected at process startup or as read-only files mounted inside a directory of the Pod filesystem.

**Why:** Baking environment names, feature flags, or config snippets directly into a container image forces you to rebuild and push new layers for every tiny setting change. It also breaks the best practice of promoting one identical, tested image from staging to production. Externalizing settings into a ConfigMap lets your team version application code and runtime configuration separately and adjust environment parameters rapidly without altering the underlying binary or base image.

**How:** Declare `kind: ConfigMap` with string values under `data`. Deployments consume ConfigMaps in two clean patterns: `envFrom` with `configMapRef` imports every key together as environment variables, while a `configMap` volume mounts keys as individual files—ideal for HTML pages, nginx configs, or structured config files. Never store credentials, private keys, or sensitive certificates inside a ConfigMap; Kubernetes provides the `Secret` resource specifically so sensitive items stay separated and can receive tighter RBAC permissions.

**Common mistakes:** Writing unquoted numbers, ports, or booleans inside `data` is valid YAML, but the API server rejects it: every value in `data` must be a string. Editing a ConfigMap also does not refresh environment variables inside a running process—those are copied once when the container starts, so you must trigger `kubectl rollout restart deploy/name` to pick up changes. A misspelled reference inside `configMapRef` leaves the Pod stuck in `CreateContainerConfigError` until corrected.

**How to check it:** Inspect the stored object using `kubectl get cm -n namespace name -o yaml` to confirm exact keys and string values. Next verify the Deployment references the exact ConfigMap name via `get deploy -o yaml` and reaches `1/1 Running` cleanly. When you want to confirm the value actually seen by the process, inspect container logs or run `kubectl exec` to print `env` or read the mounted file.

## Example: ConfigMaps and environment variables

Create a ConfigMap and load all keys as environment variables into a worker Pod.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  namespace: demo-config
data:
  APP_ENV: staging
  LOG_LEVEL: info
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-worker
  namespace: demo-config
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-worker
  template:
    metadata:
      labels:
        app: demo-worker
    spec:
      containers:
        - name: worker
          image: busybox:1.36
          envFrom:
            - configMapRef:
                name: demo-settings
          command: ["sh", "-c", "echo $APP_ENV $LOG_LEVEL && sleep 3600"]
```

```sh
kubectl create namespace demo-config --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f app.yaml
kubectl -n demo-config get cm demo-settings -o yaml
kubectl -n demo-config logs deploy/demo-worker
```

# Persistent storage with PVCs

**What it is:** A PersistentVolume (PV) represents real backing storage provisioned inside the cluster, while a PersistentVolumeClaim (PVC) is the application's request specifying required size and access mode. Pods mount the PVC into a chosen container directory just like any regular filesystem path.

**Why:** A container's own writable layer is ephemeral and disappears the moment its Pod is deleted, replaced, or rescheduled onto another node. Databases, generated reports, uploaded files, and stateful workers need storage whose lifecycle stays independent of any individual Pod. PVCs decouple your workload YAML from underlying storage hardware so the exact same manifest runs smoothly on single-node k3s local storage as well as networked block volumes in larger clusters.

**How:** In a `PersistentVolumeClaim`, declare `accessModes` (typically `ReadWriteOnce` when one node mounts the volume read-write) and `resources.requests.storage` (for example `100Mi`). Reference that claim under `spec.volumes` with `persistentVolumeClaim.claimName`, then connect it inside the container via `volumeMounts[].mountPath`. Single-node k3s includes the `local-path` dynamic provisioner by default, which automatically creates a host directory and binds the PersistentVolume as soon as the first Pod requests the claim.

**Common mistakes:** New learners often worry when a PVC reads `Pending` before any Pod runs: with `WaitForFirstConsumer` binding mode, the provisioner intentionally waits until the scheduler chooses a node for the consuming Pod. Typing a slightly different name in `claimName` versus `metadata.name` leaves startup stalled in `Pending (FailedScheduling)`. You should also avoid scheduling two Pods on separate nodes to write simultaneously into one `ReadWriteOnce` claim.

**How to check it:** Run `kubectl get pvc -n namespace` and verify `STATUS` transitions to `Bound` showing the assigned capacity and volume name. Confirm the Pod reports `1/1 Running` and inspect `get pod -o yaml` to confirm `mountPath` points to `/data` (or the intended folder). If a claim remains stuck in `Pending`, `kubectl describe pvc` displays events from the storage provisioner or flags a missing default StorageClass.

## Example: Persistent storage with PVCs

Request a 100Mi claim and mount it at `/data` inside a simple writer Pod.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: demo-data
  namespace: demo-storage
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 100Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: demo-writer
  namespace: demo-storage
spec:
  containers:
    - name: writer
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /data/status.txt && sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: demo-data
```

```sh
kubectl create namespace demo-storage --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f pvc-pod.yaml
kubectl -n demo-storage get pvc,pod
```

# Health probes and resource limits

**What it is:** A `readinessProbe` checks whether a Pod is ready to accept Service traffic, whereas a `livenessProbe` detects a wedged process that needs restarting. Resource `requests` tell the scheduler how much CPU and memory a container needs to land on a node, while `limits` enforce its upper boundary.

**Why:** Seeing `STATUS: Running` only confirms the container process started—it does not guarantee the web server has finished warming up or answers HTTP requests cleanly. Without readiness probes, Services route user requests into Pods that fail or time out. Without CPU and memory limits, a single runaway leak can exhaust node memory and trigger evictions across unrelated healthy services sharing the host.

**How:** For lightweight web workloads such as `nginx:alpine`, an `httpGet` readiness probe targeting path `/` on port `80` offers fast, reliable feedback. Tune `initialDelaySeconds` and `periodSeconds` so startup stays smooth without flooding logs with premature checks. Pair probes with sensible `requests` (for instance `50m` CPU and `32Mi` memory) and clear `limits` (`200m` CPU and `128Mi` memory). Remember how enforcement differs: reaching a CPU limit throttles the process, while exceeding a memory limit kills the container with an OOMKill event.

**Common mistakes:** Pointing a readiness probe at a nonexistent path returning `404` or the wrong TCP port leaves the Pod `Running` yet `0/1` indefinitely, silently removing it from every Service Endpoint. Setting memory limits too low induces repeated restarts even when the application is healthy. Wiring a liveness probe to an external database or third-party API also causes cascading restarts whenever that upstream dependency experiences a brief blip.

**How to check it:** Watch `kubectl get deploy -n namespace` until every replica reaches ready state (`1/1` or `N/N`). Confirm both the probe block and `resources` entries appear in `get deploy -o yaml`. Whenever readiness refuses to turn green, `kubectl describe pod` records `Unhealthy` warning events showing the exact failure reason and HTTP status code received.

## Example: Health probes and resource limits

Protect a web Deployment with an HTTP readiness probe and CPU/memory boundaries.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: demo-health
  namespace: demo-health
spec:
  replicas: 1
  selector:
    matchLabels:
      app: demo-health
  template:
    metadata:
      labels:
        app: demo-health
    spec:
      containers:
        - name: web
          image: nginx:alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

```sh
kubectl create namespace demo-health --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deployment.yaml
kubectl -n demo-health rollout status deploy/demo-health --timeout=120s
```

# Debugging selectors and Endpoints

**What it is:** When a Service accepts traffic or displays a valid ClusterIP yet fails to reach any backing Pods, the break almost always sits along the short chain connecting Deployment template labels, Service `spec.selector`, `targetPort`, and Pod readiness status.

**Why:** Virtually all internal Kubernetes networking relies on Services feeding automatically maintained Endpoints. Because a Service object happily stays alive even with zero connected backends, knowing how to trace this four-step chain in under two minutes keeps you from restarting healthy Deployments or blaming host firewall rules for a single typo in a YAML file.

**How:** Follow a strict, repeatable order every time. First check that the Deployment and its Pods report `Ready` (`1/1 Running` with zero failing probes). Second query `kubectl get endpoints svc-name -n namespace`. If the endpoint list shows `<none>`, compare `spec.selector` character by character with live Pod labels via `kubectl get pods -n namespace --show-labels`. Third, when IP addresses appear yet connections are refused, compare `targetPort` on the Service against `containerPort` and the actual socket bound inside the container. Always repair the source YAML manifest rather than making temporary in-memory patches, then re-apply with `kubectl apply -f`.

**Common mistakes:** Updating an `app` label inside a Deployment template while forgetting to update the Service selector is the classic culprit. Copying a `targetPort` like `8080` from an unrelated template when `nginx:alpine` listens on port `80` creates the exact same symptom. Keep in mind too that a failing `readinessProbe` intentionally removes a Pod from Endpoints even when its labels match perfectly, so always inspect both readiness and labels together.

**How to check it:** Re-run `kubectl get endpoints -n namespace svc-name --no-headers` after applying the corrected manifest. Confirm at least one Pod IP appears paired with `:80` (and `<none>` is gone). Also inspect your YAML file to verify the wrong selector or port is completely removed so future applies never reintroduce the outage.

## Example: Debugging selectors and Endpoints

Inspect an empty Service, compare Pod labels, fix selector and targetPort, and re-apply.

Prepare the incident in Study Lab before running the block. Preparation writes the broken manifest. The first apply reproduces the problem in the practice cluster.

```sh
kubectl apply -f ~/study-lab/k8s/inc-selector/app.yaml
kubectl -n lab-inc-svc get endpoints portal-svc
kubectl -n lab-inc-svc describe svc portal-svc
kubectl -n lab-inc-svc get pods --show-labels
sed -i 's/portal-wrong/portal-web/; s/targetPort: 8080/targetPort: 80/' ~/study-lab/k8s/inc-selector/app.yaml
kubectl apply -f ~/study-lab/k8s/inc-selector/app.yaml
kubectl -n lab-inc-svc rollout status deploy/portal-web --timeout=120s
```

# Diagnosing CrashLoopBackOff containers

**What it is:** `CrashLoopBackOff` reports that a container starts, exits with an error, and keeps restarting while Kubernetes applies progressively longer backoff delays between attempts to keep the node from thrashing.

**Why:** This status is rarely a mysterious cluster failure—it simply tells you the main process inside the container cannot stay alive. A misspelled command, missing executable, corrupt config file, or absent required variable sets off the restart loop. Manually deleting crashing Pods wastes time because the Deployment immediately spawns identical replacements exhibiting the exact same crash.

**How:** Collect facts before modifying any YAML file. Start with `kubectl get pods -n namespace` to review restart counts and see which container is failing. Next run `kubectl describe pod name -n namespace` and inspect the last termination state and `Exit Code`: code `127` usually means command or binary not found, `1` signals a general application error, and `137` points to an OOMKill or forced termination signal. Then run `kubectl logs name -n namespace --previous` to inspect stdout and stderr from the crashed attempt before it restarted. Once you spot the root cause in the Deployment template, fix the command, image, or environment value in the manifest, re-apply it, and watch the healthy ReplicaSet roll out.

**Common mistakes:** Running `kubectl logs name` without `--previous` frequently prints nothing when a container fails immediately on startup. Supplying a one-shot command that prints text and exits also breaks workloads meant to remain running indefinitely. Editing a single Pod object live never persists across controller updates—always fix the Deployment source manifest.

**How to check it:** After applying the updated manifest, execute `kubectl rollout status deploy/name -n namespace --timeout=120s` until it prints `successfully rolled out`. Check `get deploy --no-headers` to confirm every replica reads `N/N`, then verify `kubectl get pods` shows `Running` with `RESTARTS` remaining flat instead of climbing.

## Example: Diagnosing CrashLoopBackOff containers

Read previous container logs, fix the command inside the manifest, and verify rollout health.

Prepare the incident in Study Lab before running the block. Preparation writes the broken manifest. The first apply reproduces the problem in the practice cluster.

```sh
kubectl apply -f ~/study-lab/k8s/inc-crash/worker.yaml
kubectl -n lab-inc-crash get pods
kubectl -n lab-inc-crash describe pod -l app=batch-worker
kubectl -n lab-inc-crash logs --previous -l app=batch-worker --pod-running-timeout=20s || kubectl -n lab-inc-crash get pods
sed -i 's/"-ec", "missing_binary && sleep 3600"/"-c", "echo worker-ready \&\& sleep 3600"/' ~/study-lab/k8s/inc-crash/worker.yaml
kubectl apply -f ~/study-lab/k8s/inc-crash/worker.yaml
kubectl -n lab-inc-crash rollout status deploy/batch-worker --timeout=120s
```

# Web application with RBAC

**What it is:** Real applications rarely deploy standalone or inherit broad administrator privileges. This capstone project unites a dedicated Namespace, least-privilege RBAC, external ConfigMap content, HTTP readiness probes, CPU/memory limits, multiple replicas, and a ClusterIP Service inside one clean multi-document manifest.

**Why:** If a compromised container runs using an over-privileged default or cluster-admin account, an attacker can enumerate or destroy unrelated workloads across the entire cluster. Creating a dedicated `ServiceAccount` bound through a `RoleBinding` to a narrow `Role` applies least privilege by design. Pairing that identity with ConfigMap-backed web content, readiness probes, and sensible resource limits delivers a reproducible, maintainable, safer baseline from day one.

**How:** Organize the manifest into clear YAML blocks separated by `---`: start with the `Namespace`, then the `ServiceAccount`, next a `Role` granting only `get` and `list` on `pods` (`apiGroups: [""]`), and a `RoleBinding` connecting that account to the role. Add a `ConfigMap` carrying `index.html`, then define a `Deployment` referencing `serviceAccountName`, running two `nginx:alpine` replicas with HTTP readiness probes, requests and limits, and mounting `site-html` read-only at `/usr/share/nginx/html`. Finish with a `ClusterIP` Service forwarding port `80` to `targetPort: 80` matching the Pod label.

**Common mistakes:** Misspelling `apiGroup: rbac.authorization.k8s.io` inside the `RoleBinding` blocks creation immediately. Omitting `metadata.namespace` from even one resource leaves it orphaned in `default`, disconnected from the rest of the application. Always set `readOnly: true` on static ConfigMap volume mounts so processes cannot tamper with expected files, and double-check that `serviceAccountName` matches the exact account name you created.

**How to check it:** Validate every layer inside the project namespace separately: confirm `ServiceAccount`, `Role`, and `RoleBinding` appear; confirm the `Deployment` reports `2/2` ready; inspect the `ConfigMap` YAML for the expected heading; and verify `site-svc` Endpoints list live addresses on `:80` without `<none>`.

## Example: Web application with RBAC

Least-privilege read-only RBAC snippet for Pods inside a dedicated namespace.

Save this snippet as manifest.yaml. It only creates RBAC objects. The full project adds the html volume, 50m/32Mi requests and 200m/128Mi limits.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-reader
  namespace: demo-project
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-viewer
  namespace: demo-project
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-reader-view
  namespace: demo-project
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: demo-project
roleRef:
  kind: Role
  name: pod-viewer
  apiGroup: rbac.authorization.k8s.io
```

```sh
kubectl create namespace demo-project --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f manifest.yaml
kubectl -n demo-project get sa,role,rolebinding,deploy,svc,endpoints
```
