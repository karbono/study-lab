# Local inventory and first Ansible playbook

**What it is:** Ansible is an agentless automation tool that reads an inventory of target hosts and executes declarative YAML playbooks over SSH or a local connection. Each task inside a playbook calls a dedicated module—creating folders, copying files, installing packages, adjusting permissions, or managing services—designed to converge the host toward an explicit, repeatable target state.

**Why:** Typing ad-hoc shell commands by hand works once, yet quickly breaks down when you must repeat the exact same procedure across ten servers or rebuild a host months later during incident recovery. Playbooks record every change as versioned, reviewable code and guarantee idempotency: when a directory or file already matches the requested contents and mode, Ansible reports `ok` and leaves it completely untouched on subsequent runs.

**How:** Always begin with an explicit `inventory.ini` file listing hosts and connection parameters. When practicing against your own host without SSH, set `ansible_connection=local` and `ansible_python_interpreter=/usr/bin/python3` so Ansible skips SSH prompts and avoids guessing an unexpected Python interpreter. Inside the playbook define the play name, target `hosts`, `gather_facts`, and ordered `tasks`. Use `ansible.builtin.file` for directories and `ansible.builtin.copy` for small files, always quoting `mode` values such as `"0644"` so YAML does not convert them into decimal integers. Rely on `{{ playbook_dir }}` so file destinations stay anchored next to the playbook no matter where you invoke `ansible-playbook`.

**Common mistakes:** Leaving `mode: 644` unquoted reads as decimal instead of octal and applies unexpected permissions. Relying on imperative one-off commands also leaves no auditable record behind, while hardcoding relative paths breaks whenever `ansible-playbook` runs from another working directory. Another subtle pitfall is mixing up host group names in `inventory.ini` with the `hosts:` pattern inside your play, causing Ansible to skip every host with a warning.

**How to check it:** Start with a quick connectivity check via `ansible -i inventory.ini all -m ping` to verify Ansible reads the inventory and locates Python properly. Then execute `ansible-playbook -i inventory.ini site.yml` twice back-to-back: the first run shows `changed` tasks as directories and files are created, while the second should finish cleanly with `ok`, `changed=0`, and `failed=0`.

## Example: Local inventory and first Ansible playbook

Minimal local inventory and idempotent playbook creating a folder and marker file.

```sh
mkdir -p ~/study-lab/automation/intro
cat <<'EOF' > ~/study-lab/automation/intro/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/intro/site.yml
---
- name: Prepare welcome file
  hosts: local
  gather_facts: false
  tasks:
    - name: Ensure output folder exists
      ansible.builtin.file:
        path: "{{ playbook_dir }}/out"
        state: directory
        mode: "0755"
    - name: Write welcome marker
      ansible.builtin.copy:
        dest: "{{ playbook_dir }}/out/welcome.txt"
        content: "managed-by-ansible\n"
        mode: "0644"
EOF
ansible-playbook -i ~/study-lab/automation/intro/inventory.ini ~/study-lab/automation/intro/site.yml
```

# Variables and Jinja2 templates in Ansible

**What it is:** Variables lift changing parameters—such as service names, listening ports, flags, and environment labels—out of task definitions, while Jinja2 is Ansible's built-in templating engine for generating complete configuration files from a shared blueprint populated dynamically with those values at runtime.

**Why:** Hardcoding ports, environment names, users, and file paths directly inside tasks forces you to duplicate entire playbooks for development, staging, and production. That duplication quickly breeds subtle drift whenever someone updates one copy and forgets another. Separating task logic (`render.yml`), file structure (`app.conf.j2`), and environment data (`vars.yml`) lets you edit a single value in a small file and regenerate clean, consistent outputs without copy-paste errors or mismatched settings.

**How:** Store environment-specific values inside `vars.yml` and import them into the play using `vars_files`. Author the template with a `.j2` extension and double curly braces `{{ variable_name }}` wherever dynamic values belong, keeping filters or conditionals simple so any teammate can read them later. Invoke `ansible.builtin.template` specifying `src`, `dest`, and a quoted `mode` such as `"0640"`. Whenever the destination file lives inside a brand-new subfolder, create that parent directory first with `ansible.builtin.file` and `state: directory` so fresh runs succeed cleanly from zero. Remember that variable precedence also lets you override a single value from the command line with `-e` during testing without modifying committed files.

**Common mistakes:** Misspelling a variable name inside the template stops execution immediately with an undefined-variable error, safely preventing broken or blank configuration files from landing on disk. Confusing `copy` with `template` is another common trap: `copy` writes literal `{{ app_name }}` text instead of substituting the variable value. Avoid mixing tabs and spaces in YAML files, and remember to keep trailing newlines explicit when comparing rendered output.

**How to check it:** Run `ansible-playbook` with `--check --diff` before applying real changes so you can inspect the exact lines that would be written or modified. After applying the playbook, read the generated file contents with `cat` and verify exact permissions with `stat -c '%a %n'`. Re-running without editing `vars.yml` or the template should report `changed=0` and `failed=0`.

## Example: Variables and Jinja2 templates in Ansible

Clean separation across variables, Jinja2 template, and rendering run.

```sh
mkdir -p ~/study-lab/automation/templates
cat <<'EOF' > ~/study-lab/automation/templates/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/templates/vars.yml
---
app_name: catalog
app_port: 8091
app_env: production
EOF
cat <<'EOF' > ~/study-lab/automation/templates/app.conf.j2
name={{ app_name }}
port={{ app_port }}
env={{ app_env }}
EOF
cat <<'EOF' > ~/study-lab/automation/templates/render.yml
---
- name: Render app configuration
  hosts: local
  gather_facts: false
  vars_files:
    - vars.yml
  tasks:
    - name: Create dist folder
      ansible.builtin.file:
        path: "{{ playbook_dir }}/dist"
        state: directory
        mode: "0755"
    - name: Render configuration file
      ansible.builtin.template:
        src: app.conf.j2
        dest: "{{ playbook_dir }}/dist/app.conf"
        mode: "0640"
EOF
ansible-playbook -i ~/study-lab/automation/templates/inventory.ini ~/study-lab/automation/templates/render.yml
```

# Handlers and systemd services

**What it is:** An Ansible handler is a special task that stays idle until notified via `notify` by another task that actually reported `changed`. When managing `systemd` units and background services, handlers let you trigger reloads or restarts only when a unit file or configuration genuinely changed on disk.

**Why:** Restarting a daemon on every single playbook run drops active connections, interrupts users, and fills logs with meaningless restart noise. Conversely, writing or editing a `.service` unit file inside `/etc/systemd/system/` without executing `daemon_reload` leaves `systemd` running stale definitions from memory, causing failed starts or silently ignored options. Handlers solve both problems cleanly, declaratively, and automatically while keeping subsequent playbook runs completely quiet when nothing drifted.

**How:** Enable `become: true` explicitly whenever tasks write under `/etc/systemd/system/` or `/srv/`, because regular user accounts cannot modify system unit files. Attach `notify: Handler name` to the task that deploys the `.service` file. Define that handler with `ansible.builtin.systemd_service` setting `daemon_reload: true` and `state: restarted`. Insert `ansible.builtin.meta: flush_handlers` whenever the daemon reload must execute before a subsequent task starts and enables the brand-new unit inside the very same play. Keep `ExecStart` paths absolute (for example `/usr/bin/python3`) because `systemd` uses a minimal default `PATH`.

**Common mistakes:** Even a single-character mismatch between `notify` and the handler `name` prevents the handler from running, leaving stale units in memory. Attempting to start a newly created unit before running `daemon_reload` also fails immediately. Remember too that `started` does not imply `enabled`: omitting `enabled: true` leaves the service offline after the next reboot. Always check that the listening address matches the exercise (`127.0.0.1` when serving local-only traffic).

**How to check it:** Execute the playbook twice back-to-back and verify the second run leaves the running service untouched (`changed=0`). Confirm live status with `systemctl is-active name`, verify boot persistence with `systemctl is-enabled name`, and run a local `curl` request verifying the exact HTTP status and body on the bound port.

## Example: Handlers and systemd services

Deploying a systemd unit with a handler and flushing before starting.

```sh
mkdir -p ~/study-lab/automation/service
cat <<'EOF' > ~/study-lab/automation/service/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/service/deploy.yml
---
- name: Deploy study-worker systemd service
  hosts: local
  become: true
  gather_facts: false
  tasks:
    - name: Ensure web folder exists
      ansible.builtin.file:
        path: /srv/auto-web
        state: directory
        mode: "0755"
    - name: Write index page
      ansible.builtin.copy:
        dest: /srv/auto-web/index.html
        content: "automation-ok\n"
        mode: "0644"
    - name: Install systemd unit
      ansible.builtin.copy:
        dest: /etc/systemd/system/study-worker.service
        mode: "0644"
        content: |
          [Unit]
          Description=Study Lab HTTP worker
          After=network.target

          [Service]
          Type=simple
          DynamicUser=yes
          ExecStart=/usr/bin/python3 -m http.server 8092 --bind 127.0.0.1 --directory /srv/auto-web
          Restart=on-failure

          [Install]
          WantedBy=multi-user.target
      notify: Reload and restart worker
    - name: Apply unit reload before starting
      ansible.builtin.meta: flush_handlers
    - name: Ensure worker is running and enabled
      ansible.builtin.systemd_service:
        name: study-worker
        state: started
        enabled: true
  handlers:
    - name: Reload and restart worker
      ansible.builtin.systemd_service:
        name: study-worker
        daemon_reload: true
        state: restarted
EOF
ansible-playbook -i ~/study-lab/automation/service/inventory.ini ~/study-lab/automation/service/deploy.yml
```

# Reusable role layout

**What it is:** An Ansible role packages tasks, Jinja2 templates, default variables, handlers, and static files inside a standardized directory tree so teams can share and reuse the exact same configuration unit across multiple playbooks, hosts, and environments without duplicating task logic.

**Why:** Long monolithic playbooks packed with dozens of unrelated tasks quickly grow difficult to read, review, test, and reuse safely. Wrapping each focused responsibility—such as a banner configuration, baseline package set, or local web worker—inside a compact, self-contained role lets callers override only a couple of variables while sharing one clean implementation across projects. Updating a fix inside the role automatically improves every playbook that references it on the next run.

**How:** Inside `roles/role_name/`, Ansible expects exact subfolder names: `tasks/main.yml` contains task steps, `defaults/main.yml` sets safe lowest-precedence defaults, `templates/` stores Jinja2 `.j2` files, `files/` holds static assets, and `handlers/main.yml` holds optional handlers. From the root playbook, list `roles: [role_name]` and override variables under the play's `vars:` mapping (or inside host/group variable files for larger fleets). Reference `{{ playbook_dir }}` explicitly inside local paths so output locations stay predictable regardless of which directory you invoke `ansible-playbook` from. Notice that `template: src: banner.txt.j2` resolves relative to the role's own `templates/` directory automatically without needing a full path.

**Common mistakes:** Placing defaults inside `vars/main.yml` instead of `defaults/main.yml` defeats easy customization because `vars/` carries much higher precedence than inventory or play variables. Misnaming `roles/` or locating it outside the playbook directory without configuring `roles_path` in `ansible.cfg` also breaks discovery. Avoid hardcoding environment-specific names, ports, or paths inside shared role templates when they belong in `defaults/main.yml`.

**How to check it:** Run `ansible-playbook -i inventory.ini site.yml` and watch task headers display the role prefix (`motd_card : ...`), proving Ansible discovered and executed your role tasks. Inspect the generated output file under `out/` to confirm the overridden value won over the default. Re-running the playbook without edits should conclude cleanly with `changed=0` and `failed=0`.

## Example: Reusable role layout

Minimal role tree with defaults overridden from the main playbook.

```sh
mkdir -p ~/study-lab/automation/roles-lab/roles/motd_card/{defaults,tasks,templates}
cat <<'EOF' > ~/study-lab/automation/roles-lab/inventory.ini
[local]
localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/roles/motd_card/defaults/main.yml
---
team_name: default-team
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/roles/motd_card/templates/banner.txt.j2
Managed team: {{ team_name }}
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/roles/motd_card/tasks/main.yml
---
- name: Ensure out directory exists
  ansible.builtin.file:
    path: "{{ playbook_dir }}/out"
    state: directory
    mode: "0755"
- name: Render banner
  ansible.builtin.template:
    src: banner.txt.j2
    dest: "{{ playbook_dir }}/out/banner.txt"
    mode: "0644"
EOF
cat <<'EOF' > ~/study-lab/automation/roles-lab/site.yml
---
- name: Apply motd_card role
  hosts: local
  gather_facts: false
  vars:
    team_name: ops-core
  roles:
    - motd_card
EOF
ansible-playbook -i ~/study-lab/automation/roles-lab/inventory.ini ~/study-lab/automation/roles-lab/site.yml
```

# Debugging a broken playbook

**What it is:** Debugging an Ansible playbook means inspecting failure layers systematically in a fixed order instead of guessing at random edits: validate YAML syntax and indentation first, inspect variables and parent paths second, check module arguments and permissions third, and verify idempotency last.

**Why:** Automation magnifies small defects dramatically: a single typo in a variable name halts rollouts halfway through, while an overly permissive mode like `0666` pushes insecure world-writable permissions across every managed host simultaneously. Using Ansible's built-in validation and dry-run flags isolates root causes in seconds and avoids leaving temporary manual patches that break the next automated execution.

**How:** Begin with `ansible-playbook --syntax-check playbook.yml` to catch indentation slips, stray colons, or malformed mappings before touching any target host. Next run `--check --diff` to preview exact line-by-line file changes and spot undefined variables or missing parent directories without writing anything to disk. Add `-v` or `-vv` whenever you need full module inputs and return payloads to understand why a task behaved unexpectedly. At the same time, inspect every `mode` value on environment and configuration files so internal application settings never end up world-writable or readable by unprivileged users unnecessarily. Always fix the playbook itself so rerunning converges the host cleanly from scratch.

**Common mistakes:** Skipping directory creation before `copy` or `template` reliably fails with a missing parent path error. Patching generated output files by hand on the server instead of editing the playbook merely masks the bug until the next run overwrites your manual work. Adding `ignore_errors: true` to hide failing tasks buries genuine problems and hides broken configuration states. Similarly, leaving `0666` untouched once the task stops crashing leaves a real security flaw behind.

**How to check it:** After fixing the playbook, repeat `--syntax-check`, execute the real run without `--check`, verify `failed=0`, read the generated file contents directly, and confirm exact permissions via `stat -c '%a %n'`. A second consecutive run should settle at `changed=0` and `failed=0`, confirming idempotency.

## Example: Debugging a broken playbook

Standard check sequence before and after repairing a broken playbook.

```sh
cd ~/study-lab/automation/inc-playbook
ansible-playbook -i inventory.ini fix.yml --syntax-check
ansible-playbook -i inventory.ini fix.yml --check --diff
cat <<'EOF' > ~/study-lab/automation/inc-playbook/fix.yml
---
- name: Fix environment output
  hosts: local
  gather_facts: false
  vars:
    target_dir: "{{ playbook_dir }}/out"
  tasks:
    - name: Ensure output directory exists
      ansible.builtin.file:
        path: "{{ target_dir }}"
        state: directory
        mode: "0755"
    - name: Write app env
      ansible.builtin.copy:
        dest: "{{ target_dir }}/app.env"
        content: "APP_MODE=strict\n"
        mode: "0600"
    - name: Write status
      ansible.builtin.copy:
        dest: "{{ target_dir }}/status.txt"
        content: "ready\n"
        mode: "0644"
EOF
ansible-playbook -i ~/study-lab/automation/inc-playbook/inventory.ini ~/study-lab/automation/inc-playbook/fix.yml
```

# Local resources and state with OpenTofu

**What it is:** OpenTofu is a declarative infrastructure-as-code tool compatible with the Terraform ecosystem. It reads `.tf` files written in HCL, compares your desired resource configuration against its tracked state file (`terraform.tfstate`), and builds an explicit execution plan before modifying or deleting any managed resource.

**Why:** Unlike an imperative shell script that only knows how to create items and loses track on the second run, OpenTofu remembers every resource it owns along with its attributes and dependencies. Updating an attribute plans a targeted change or replacement; deleting a resource block schedules cleanup automatically. Practicing first with built-in `terraform_data` and the `hashicorp/local` provider lets you master the complete lifecycle (`init`, `plan`, `apply`, `state`, `output`) in seconds with zero cloud accounts, API keys, or billing risk.

**How:** Declare `terraform { required_providers { ... } }` to specify required plugins explicitly without pinning brittle patch versions unnecessarily. Use `terraform_data` to manage values or release identifiers directly inside state, `local_file` to materialize files on disk, and `output` to expose useful results once applied. Execute `tofu init -input=false` to initialize the working directory and fetch the small local provider binary. Review `tofu plan` carefully to inspect every planned action before running `tofu apply -auto-approve -input=false`. Always anchor local paths with `${path.module}` so files land where expected.

**Common mistakes:** Skipping `tofu init` in a new directory blocks every subsequent command immediately. Editing `terraform.tfstate` manually instead of updating `.tf` source files corrupts the link between declared code and real objects. Leaving out `${path.module}` on local paths can also scatter generated files whenever `tofu` runs from a parent or sibling directory. Committing `.terraform/` caches or state files carelessly into shared repositories creates noisy diffs and potential leaks in real projects.

**How to check it:** Run `tofu state list` to confirm managed resource addresses inside state and `tofu output name` to print exported values cleanly. Finally inspect the physical file on disk to verify it exists with the exact declared contents, and verify `tofu plan` reports zero pending changes afterward.

## Example: Local resources and state with OpenTofu

Zero-cloud starter combining `terraform_data`, `local_file`, and an output.

```hcl
terraform {
  required_providers {
    local = {
      source = "hashicorp/local"
    }
  }
}

resource "terraform_data" "release" {
  input = "v1.0"
}

resource "local_file" "manifest" {
  filename = "${path.module}/generated/release.txt"
  content  = "release=${terraform_data.release.output}\n"
}

output "release_version" {
  value = terraform_data.release.output
}
```

```sh
tofu init -input=false
tofu plan
tofu apply -auto-approve -input=false
tofu state list
tofu output release_version
```

# Local modules and for_each loops in OpenTofu

**What it is:** An OpenTofu module is a directory of `.tf` files encapsulating reusable resources behind explicit input variables and exported outputs. The `for_each` meta-argument creates one resource or module instance per entry inside a set or map, assigning each instance a meaningful logical key.

**Why:** Copy-pasting nearly identical resource blocks for every microservice or environment guarantees drift the moment a shared naming rule, folder path, or security default changes. Modules keep the blueprint in one clean, maintainable place, while `for_each` tracks every instance by a stable logical name (`module.svc["api"]`, `module.svc["worker"]`) rather than a brittle numeric list index that shifts when entries are inserted or removed.

**How:** Create `modules/service_cfg/main.tf` declaring `variable` blocks for the service name and output directory, plus a `local_file` resource writing each configuration file. In the root `main.tf`, invoke `module "svc"` with `source = "./modules/service_cfg"` and `for_each = toset(["api", "worker"])`. Pass `each.value` into `service_name` and `${path.module}/out` into `out_dir`, then expose `output "services"` with `sort(keys(module.svc))` so outputs remain deterministic across runs. Adding another service later requires only appending its name to the `toset(...)` list.

**Common mistakes:** Create ~/study-lab/automation/tofu-modules/modules/service_cfg/main.tf accepting service_name and writing out/<service_name>.conf containing service=<service_name>. Pass out_dir from the project root, not the child module directory. The keys of module.svc come from for_each. A module output exposes the name of each service.

**How to check it:** After `tofu init` and `tofu apply`, verify `tofu state list` displays both `module.svc["api"]` and `module.svc["worker"]`, inspect `tofu output services`, and check the contents of every generated file under `out/`. Running `tofu plan` again should report zero pending changes, proving state and disk match cleanly.

## Example: Local modules and for_each loops in OpenTofu

Instantiating a local module across named services using `toset` and `for_each`.

```sh
mkdir -p ~/study-lab/automation/tofu-modules/modules/service_cfg
cat <<'EOF' > ~/study-lab/automation/tofu-modules/modules/service_cfg/main.tf
variable "service_name" {
  type = string
}

variable "out_dir" {
  type = string
}

resource "local_file" "cfg" {
  filename = "${var.out_dir}/${var.service_name}.conf"
  content  = "service=${var.service_name}\n"
}

output "service_name" {
  value = var.service_name
}
EOF
cat <<'EOF' > ~/study-lab/automation/tofu-modules/main.tf
terraform {
  required_providers {
    local = {
      source = "hashicorp/local"
    }
  }
}

module "svc" {
  source       = "./modules/service_cfg"
  for_each     = toset(["api", "worker"])
  service_name = each.value
  out_dir      = "${path.module}/out"
}

output "services" {
  value = sort(keys(module.svc))
}
EOF
cd ~/study-lab/automation/tofu-modules
tofu init -input=false
tofu apply -auto-approve -input=false
tofu output services
```

# Fixing configuration errors and drift in OpenTofu

**What it is:** Configuration errors stop OpenTofu before execution begins—for example referencing an undefined variable, mistyping a resource attribute, or passing mismatched types. Drift happens after applying, when someone alters or removes a managed resource outside OpenTofu so live reality diverges from declared `.tf` files and stored state.

**Why:** Mixing ad-hoc manual hotfixes with declarative infrastructure tooling makes future deployments unpredictable, risky, or destructive. Catching mistakes early with validation and reconciling every change exclusively through `plan` and `apply` ensures repository code stays the single trustworthy source of truth across your entire team and prevents silent regressions.

**How:** Run `tofu init` and then `tofu validate` inside the project folder: it parses HCL, checks cross-references, validates types, and flags broken expressions or unknown arguments in under a second without touching live state or disk files. When it reports an invalid reference such as `var.env_name_typo`, match it against the declared `variable` block inside `main.tf` and fix the source file directly. Next execute `tofu plan` to compare declared state against disk or remote reality—even when someone manually deleted a generated file—and inspect every proposed creation, update, or replacement carefully before running `tofu apply -auto-approve -input=false`.

**Common mistakes:** Passing temporary CLI variables to mask a typo leaves the repository broken for everyone else on the team. Deleting `terraform.tfstate` to start over in a real environment strips OpenTofu of ownership over existing resources and risks creating duplicates or orphaned infrastructure on the next run. Running `apply -auto-approve` blindly in production without reading the plan first can wipe resources you expected to keep. Ignoring drift warnings after a manual emergency change also invites a second outage during the next routine deployment.

**How to check it:** Inspect stored attributes with `tofu state show terraform_data.env_state`, verify `tofu output active_env` returns `staging`, and check `cat out/env.conf` to confirm the file on disk matches the declared variable. Re-run `tofu plan` to confirm zero remaining differences and verify `tofu validate` exits cleanly with status zero.

## Example: Fixing configuration errors and drift in OpenTofu

Catching an invalid reference, fixing the file, and reconciling state.

```sh
cd ~/study-lab/automation/inc-drift
tofu init -input=false
tofu validate || echo var.env_name_typo
sed -i 's/var.env_name_typo/var.env_name/' main.tf
tofu validate
tofu apply -auto-approve -input=false
echo env=test > out/env.conf
tofu plan -input=false
tofu apply -auto-approve -input=false
tofu state show terraform_data.env_state
```

# Combining OpenTofu and Ansible

**What it is:** Real automation pipelines divide responsibilities cleanly between both tools: OpenTofu declares infrastructure, manages lifecycle state, and exports inventory plus parameters, while Ansible consumes those generated artifacts to configure software, templates, permissions, and running services inside each target host.

**Why:** Forcing pure playbooks to manage complex infrastructure re-invents state tracking, dependency graphs, and execution planning from scratch. Conversely, writing application templates, file permissions, and systemd service workflows inside HCL quickly grows clumsy and hard to maintain. Chaining both tools plays to each strength: deterministic tracked state on one side and idempotent host configuration on the other. Updating one version value in OpenTofu propagates cleanly across generated inventory and Ansible outputs without duplicated edits.

**How:** Separate the repository into clean folders: `infra/` stores OpenTofu configuration, `generated/` holds automatically emitted handoff files (`inventory.ini` and `vars.yml`), `playbooks/` stores Ansible playbooks, and `deployed/` receives the final rendered release config. OpenTofu declares `terraform_data.stack` (`portal-v2`), writes the inventory and variables via `local_file`, and exports `output "stack_release"`. Ansible then runs `configure.yml` using that generated inventory, imports `vars.yml` through `vars_files`, creates `deployed/`, and writes `deployed/release.conf` with mode `"0640"`.

**Common mistakes:** Relying on the caller's working directory breaks runs whenever commands execute from a parent or sibling folder. Using `${path.module}` in OpenTofu and `{{ playbook_dir }}` in Ansible keeps both sides portable everywhere. Never edit files inside `generated/` by hand because the next `tofu apply` overwrites them automatically. Remember also to run `tofu apply` before `ansible-playbook` whenever a shared stack variable changes so Ansible consumes fresh data rather than stale handoff files.

**How to check it:** Verify OpenTofu first via `state list` and `output stack_release`, confirm both `generated/inventory.ini` and `deployed/release.conf` exist, and inspect contents (`release=portal-v2`, `port=8093`) plus permissions (`640`) on the resulting file. A second pass of `tofu plan` and `ansible-playbook` should report zero pending changes on both tools, proving the full pipeline converges cleanly and repeatably.

## Example: Combining OpenTofu and Ansible

Combined folder layout and end-to-end execution order.

```sh
mkdir -p ~/study-lab/automation/project/{infra,playbooks}
cat <<'EOF' > ~/study-lab/automation/project/infra/main.tf
terraform {
  required_providers {
    local = {
      source = "hashicorp/local"
    }
  }
}

resource "terraform_data" "stack" {
  input = "portal-v2"
}

resource "local_file" "inventory" {
  filename = "${path.module}/../generated/inventory.ini"
  content  = "[local]\nlocalhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3\n"
}

resource "local_file" "vars" {
  filename = "${path.module}/../generated/vars.yml"
  content  = "release: ${terraform_data.stack.output}\nservice_port: 8093\n"
}

output "stack_release" {
  value = terraform_data.stack.output
}
EOF
cd ~/study-lab/automation/project/infra
tofu init -input=false
tofu apply -auto-approve -input=false
cat <<'EOF' > ~/study-lab/automation/project/playbooks/configure.yml
---
- name: Configure release output
  hosts: local
  gather_facts: false
  vars_files:
    - "{{ playbook_dir }}/../generated/vars.yml"
  tasks:
    - name: Create deployed folder
      ansible.builtin.file:
        path: "{{ playbook_dir }}/../deployed"
        state: directory
        mode: "0755"
    - name: Write release configuration
      ansible.builtin.copy:
        dest: "{{ playbook_dir }}/../deployed/release.conf"
        content: "release={{ release }}\nport={{ service_port }}\n"
        mode: "0640"
EOF
ansible-playbook -i ~/study-lab/automation/project/generated/inventory.ini ~/study-lab/automation/project/playbooks/configure.yml
```
