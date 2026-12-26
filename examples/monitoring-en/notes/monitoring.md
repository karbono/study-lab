# What Prometheus scrapes

Prometheus does not guess which machines to watch. It discovers them because a configuration file gives it jobs, and each job gives it targets. A target is an address and a port where something exposes measurements as text. The academia job in this exercise points at 127.0.0.1:9100, the usual port of an exporter on the machine itself. The job name is academia, in lowercase, because the queries in the following chapters filter on that name. If you write it differently, the rules will not find the series.

scrape_interval says how often to ask. 30s is comfortable for practice and does not depend on one particular version of the program. global applies to jobs that do not bring their own. scrape_configs is a list. The dash in front of job_name opens an element. Indentation matters: a targets at the same level as job_name does not belong to the job. static_configs is the simplest way to name targets, without a cloud discovery.

The file is called prometheus.yml and lives in ~/study-lab/vigilancia. The check reads the text. It does not start the service, because the package and the unit change name between distributions and a port that is already busy does not say whether your file is right. When the service exists, you will check it on its own targets page, looking for the job academia in state up. Until then the contract is the file.

A configuration that does not parse does not scrape. The quotes around the address stay together, and the port's colon stays inside. Many versions also accept 127.0.0.1:9100 without quotes, but here the quotes are required so the line is single and stable.

## How to do it

Write the academia job with that target.

```yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: "academia"
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

## Typical mistakes

Naming the job Academy or academia-node. Using port 9090, which is Prometheus itself, not the exporter. Breaking the indentation and leaving targets outside the job. Saving the file in your home instead of vigilancia. Adding a second job and deleting the name the check looks for.

## How to check

~/study-lab/vigilancia/prometheus.yml must contain job_name: "academia" and 127.0.0.1:9100. If Prometheus is installed later, its targets page shows that job. If the process does not start, the configuration message points at the line. The file, on its own, can already be accepted or rejected.

# A PromQL query

PromQL is the language you use to ask about series. A series has a name and labels. up is a series Prometheus itself writes: it is 1 when the last scrape of that target worked and 0 when it failed. up{job="academia"} keeps the series of that job. Comparing it with == 0 selects the targets that are down. Comparing it with == 1 would select the ones that are fine, which is the opposite query and the failure of a later incident.

Braces filter labels. job is a label Prometheus adds with the job name. If the job is not called academia, the filter returns nothing and an alert based on it does not fire: not because the system is healthy, but because there is no series. That is why the name from the previous chapter and this query have to match.

Store the query on a single line in ~/study-lab/vigilancia/promql.txt. The check looks for that literal text, with the quotes around the label value. An extra space around == does not always change the meaning for Prometheus, but the line asked for here is exact: up{job="academia"} == 0. Do not translate job. Do not change double quotes to single quotes: PromQL accepts both, but the check compares the exact text.

You can try the query in the Prometheus interface when the service exists, pasting it into the expression box. Without the service, the review is to read the line and check that the filter and the comparison are the ones in the statement. Do not invent a numeric result: without a real scrape there is no number to show.

## How to do it

Leave this line alone in promql.txt.

```text
up{job="academia"} == 0
```

## Typical mistakes

Writing == 1 and alerting when everything is fine. Forgetting the braces and comparing every up on the machine, including jobs that are not yours. Putting the job name without quotes. Saving the query inside the scrape YAML, where it is not evaluated as a rule.

## How to check

cat ~/study-lab/vigilancia/promql.txt shows that line. When Prometheus answers, paste it into the expression box: with the exporter stopped it must show 0, and with the exporter running the series does not satisfy == 0. Query up{job="academia"} without filtering. If it is 1, an empty result for == 0 is normal. If the unfiltered series is missing, check the job and targets.

# Alert rules

A rule turns a query into an alert with a name. It lives in a file Prometheus loads apart from the scrape. The group is called academia. Inside it, alert: AcademiaCaida is the name the person who receives the notice will see. The name has no spaces, so it does not change when you copy it between files. expr is the query. for: 2m waits two minutes before calling it firing. A single failed scrape does not wake anybody. Two minutes is a short practice wait, not a universal truth: in production you choose it according to what the service can stand.

labels adds labels to the alert, different from the series labels. equipo: guardia says who handles it. Alertmanager can use it to pick the destination. If it is missing, the alert still exists, but the group does not know where it goes. This exercise sets it.

The file is ~/study-lab/vigilancia/reglas.yml. The check looks for alert: AcademiaCaida and the expression up{job="academia"} == 0. Both have to be there. An alert with the right name and the expression backwards is the incident of another chapter. Here it is born right.

Prometheus does not read this file until the main configuration names it in rule_files. In the full practice of the last chapter that link exists. Here the rule itself is what gets graded. YAML that ignores indentation makes the whole group get skipped. The dash of the rule goes under rules, not at the level of the group name.

## How to do it

Write the academia group with the alert AcademiaCaida.

```yaml
groups:
  - name: academia
    rules:
      - alert: AcademiaCaida
        expr: up{job="academia"} == 0
        for: 2m
        labels:
          equipo: guardia
```

## Typical mistakes

Naming the alert with a space. Leaving for at 0 and firing on the first failure. Using the expression of the healthy targets. Forgetting the list dash so the YAML stops being a list. Saving the rule in prometheus.yml mixed with the scrape, where this key does not mean the same thing.

## How to check

The file contains alert: AcademiaCaida and up{job="academia"} == 0. If Prometheus already loads rules, its rules page shows the name and the state. If the load fails, the log points at the YAML. Without the service, the text is enough for this exercise.

# Alertmanager groups

Alertmanager receives alerts and decides when and whom to notify. Without it, Prometheus has alerts in its memory and nobody outside hears about them. The route is the decision. receiver: guardia says that, by default, alerts go to the receiver named guardia. group_by groups by alertname, so ten targets with the same alert wait together instead of ten notices. group_wait: 30s is the initial wait so others of the same group can arrive before the first notice. 30s is a practice value, stable, and it does not depend on a version.

The receiver is an entry in the receivers list with name: guardia. The name has to be the same as receiver. If the route says guardia and the list says guardia-mail, the configuration does not load. This exercise does not ask for a real mailbox or a real webhook: the name is enough to see that the route and the receiver match. Inventing an external destination would be an account you do not have. When you have one, you will add the matching key under the receiver, without changing the name.

The file is ~/study-lab/vigilancia/alertmanager.yml. The check looks for receiver: guardia and group_wait: 30s. It does not start the process. The package is not named the same everywhere and a busy port 9093 does not validate your YAML. With the process up, its status page shows the loaded configuration. If it does not load, there is no grouping: each syntax failure leaves the process on the previous configuration or stopped.

Do not put credentials in this file. A URL with a key does not belong in an exercise. The practice receiver has none.

## How to do it

Write the route and the guardia receiver.

```yaml
route:
  receiver: guardia
  group_by: ["alertname"]
  group_wait: 30s
receivers:
  - name: guardia
```

## Typical mistakes

Grouping only by a missing label puts all alerts without that label in the same group. Check that receiver matches name and that group_wait includes a time unit. The sample receiver has no delivery integration.

## How to check

alertmanager.yml contains receiver: guardia and group_wait: 30s. With the service active, the loaded configuration repeats those two texts. If the process does not start, read the YAML error before changing times at random.

# A Grafana panel

Grafana draws queries. It does not store the measurements: it asks Prometheus for them. A panel has a title and one or more queries. The title in this exercise is panel-academia, a stable name in both languages of the course so the check does not depend on a translation. The query is up{job="academia"}, without comparing to zero: the panel shows the series, and the alert is what decides the zero. Mixing the two in the panel is not wrong in general, but here they are asked for separately.

The minimal JSON that is graded has title and a targets list with expr. Real Grafana wraps that in more keys: datasource, gridPos, graph type. Those keys change between versions of the product. The exercise does not ask you for a dashboard that imports into one particular version. It asks for the title and the expression, which survive a version change. When you use the interface, you will create the panel by hand with that title and paste the expression. The file is the contract.

It lives in ~/study-lab/vigilancia/panel.json. It should be valid JSON if you want to open it with a tool, though the check only looks for two texts. An extra quote breaks the JSON and can also break the text being sought. title is in quotes because this is JSON, not YAML. The expression is too. Double quotes are asked for in the label value here. Inside JSON those quotes are escaped with a backslash, and the check looks for the fragment up{job=\"academia\"} as it reads in the file.

## How to do it

An object with the title and the query.

```json
{
  "title": "panel-academia",
  "targets": [{ "expr": "up{job=\"academia\"}" }]
}
```

## Typical mistakes

Translating the title so it stops being panel-academia. Putting == 0 on the panel and duplicating the alert. Pointing at a datasource that does not exist and believing the practice JSON needed it. Saving a full export from another version and losing the title while reordering keys. Forgetting the expression.

## How to check

panel.json contains "title": "panel-academia" and up{job=\"academia\"}. In Grafana, the panel with that title shows 1 when the target answers and 0 when it does not. If the query returns no series, the job is not called academia or it is not being scraped.

# Loki and labels

Loki stores logs, not measurements. The practical difference is that you ask for lines of text using labels you set when you collected them. Those labels are the index. One label too many, with a different value per line, breaks the index and the system becomes expensive and useless. One label too few forces you to scan everything. The middle of this practice is the academia job and the path of the files.

Promtail reached end of life on March 2, 2026. This YAML is for reviewing legacy installations only. Use Grafana Alloy for new installations. Promtail, or whichever collector the machine uses, reads files and sets labels before sending them. __path__ says which files. /var/log/academia/*.log is the practice path: the star picks up rotated logs with that prefix. job: "academia" lines the name up with the Prometheus job, so a person searches the same way in both places. It is not a requirement of the product. It is the convention of this course.

The file is ~/study-lab/vigilancia/promtail.yml. The check looks for job: "academia" and __path__: /var/log/academia/*.log. It does not start Loki. The service, the store, and the version change, and a lab without those packages cannot pretend it received a line. When they are there, you push a test line into the file and search for it by the job label. If it does not appear, either the path is not being read or the label was not called that. The collector needs read access to logs and write access to /var/lib/promtail.

Do not put the text of the log line into a label. The text stays in the line. The label is job, and at most a stable service. The incident in the next chapter is exactly a service label set to the wrong value.

## How to do it

Declare the job and the path.

For a new installation use this block in config.alloy. Grant read access to logs and provide persistent storage for read positions.

```alloy
local.file_match "academia" {
  path_targets = [{
    __path__ = "/var/log/academia/*.log",
    job      = "academia",
    servicio = "academia",
  }]
}

loki.source.file "academia" {
  targets    = local.file_match.academia.targets
  forward_to = [loki.write.local_loki.receiver]
}

loki.write "local_loki" {
  endpoint {
    url = "http://127.0.0.1:3100/loki/api/v1/push"
  }
}
```

For the legacy Promtail exercise, save this YAML as promtail.yml.

```yaml
positions:
  filename: /var/lib/promtail/positions.yaml
clients:
  - url: http://127.0.0.1:3100/loki/api/v1/push
scrape_configs:
  - job_name: "academia"
    static_configs:
      - targets: ["localhost"]
        labels:
          job: "academia"
          __path__: /var/log/academia/*.log
```

## Typical mistakes

A path without a star that ignores rotated files. A job other than academia. Putting __path__ outside labels, where this collector does not look. Using a label whose value includes the identifier of each request. Forgetting that the configuration file does not create the log directory: the directory has to exist when the collector starts.

## How to check

promtail.yml contains the two strings. With the collector running, a line written to a .log in that folder is found by filtering on job academia. If it does not arrive, look at the path and not at the text of the line.

# An alert the wrong way round

The alert AcademiaCaida has to fire when the target does not answer. up is 1 if the last scrape went well and 0 if it went badly. The expression up{job="academia"} == 1 is true in the healthy case. Firing then notifies you when everything is fine and stays quiet when it falls over. That is the incident: the alert name says down and the comparison says the opposite.

Inspect up with the exporter stopped and again with it running. Correct the active comparison and keep the name AcademiaCaida so existing dashboards and routes that depend on the name keep working. You can document the previous failure in a comment beside the rule.

for and the labels can stay as they were. The incident does not ask you to change the wait. If you leave it at zero, the corrected alert would still be noisy. Keep 2m if it was already there, or write it if you redo the whole file. Redoing the file is safer than a half replacement that leaves both expressions.

The loose query from the second chapter should say the same thing as the rule. If promql.txt says == 0 and the rule says == 1, you are not done. This exercise corrects the rule. It is worth not contradicting it in the txt, even though the check looks at reglas.yml.

## How to do it

Configure the rule for failed targets in reglas.yml.

```yaml
groups:
  - name: academia
    rules:
      - alert: AcademiaCaida
        expr: up{job="academia"} == 0
        for: 2m
        labels:
          equipo: guardia
```

## Typical mistakes

Fixing the wording of a message and not the expr. Also inverting for or the name. Changing the job to another one so the good alert does not watch academia. Testing only with the healthy target, seeing that it does not fire, and believing it is wrong: with == 0 and a healthy target, not firing is correct.

## How to check

reglas.yml contains alert: AcademiaCaida and == 0. With Prometheus and the exporter stopped, the rule becomes pending and then firing. With the exporter running, it is not active. If it fires while running, the comparison is still backwards.

# Logs without a label

A log line without the label you are going to search on is almost invisible. You can store it and not find it. The collector in this practice had servicio: otro, a value from a service that is not the academy one. Searches for servicio academia return nothing and it looks as if there were no logs. There are logs, with the wrong label.

The fix is servicio: academia in ~/study-lab/vigilancia/etiquetas.yml. The check looks at the file, not at a real Loki, for the same reason as the rest of the course: the service may not be installed and a search is not faked. When Loki is there, the real test is to search {servicio="academia"} and see the line, and to search {servicio="otro"} and not see it.

Do not take the chance to label with the process number or the time. Those values change per line and spoil the index. servicio is stable: every line of this application shares the same one. If later there are two applications, they will be two fixed values, not one per request.

The labels file is the piece the incident leaves wrong. The promtail.yml from the previous chapter can keep job academia. You do not need to break it. Here only the servicio value is corrected. Restart the collector after saving: many of them read the configuration only at start. A check against the old process looks as if the file did nothing, and the file was already right. Look at the time of the new line and not at a result cached from before the change. Promtail reached end of life on March 2, 2026. This YAML is for reviewing legacy installations only. Use Grafana Alloy for new installations.

## How to do it

Replace the label value.

```yaml
positions:
  filename: /var/lib/promtail/positions.yaml
clients:
  - url: http://127.0.0.1:3100/loki/api/v1/push
scrape_configs:
  - job_name: "academia"
    static_configs:
      - targets: ["localhost"]
        labels:
          servicio: academia
          __path__: /var/log/academia/*.log
```

## Typical mistakes

Check that you edited etiquetas.yml and inspect the active labels section. Writing Academia with a capital and searching in lowercase will hide the line. If you remove __path__, the collector stops reading the files even if the service name is correct.

## How to check

etiquetas.yml contains servicio: academia. With the collector restarted, a new line arrives with that label. Old lines, already stored with otro, do not change: the label is set at collection time. Seeing the fix needs a new line.

# The watch desk

The desk joins the pieces so they do not contradict each other. The job is called academia in the scrape, in the query, in the rule, in the panel, and in the collector. The alert is called AcademiaCaida and its expression is the one for targets that are down, never the one for the healthy ones. The Alertmanager route delivers to guardia and waits 30s to group. The panel is titled panel-academia and draws up for that job. The collector reads /var/log/academia/*.log and labels the service as academia.

If one of those names drifts, the desk looks complete and is not. A panel that watches job nodo does not show what the academia alert watches. A rule with == 1 fires backwards. A receiver other than guardia leaves the alert without the destination this course uses. The project asks you to write the five files in agreement, in ~/study-lab/vigilancia: prometheus.yml, reglas.yml, alertmanager.yml, panel.json, and promtail.yml.

You are not asked to install the four services. Where they are installed, the next step is to point each one at these files and restart it. Where they are not, the application cannot check a live scrape and it must not simulate one. The contract of this project is that the files agree. Starting them is another step, the one for a machine that already has the software, and it shows in each piece's interface: targets up, the rule inactive while the exporter lives, and a log line findable by the job.

Review all five before calling the project done. One good file does not make up for another that still has the incident's value.

## How to do it

Write the five files with the same names as in the earlier chapters: job academia, alert AcademiaCaida with == 0, receiver guardia, title panel-academia, and path /var/log/academia/*.log. Load reglas.yml via rule_files in prometheus.yml and set alerting.alertmanagers to 127.0.0.1:9093. In promtail.yml set both job and servicio to academia.

```yaml
rule_files:
  - reglas.yml
alerting:
  alertmanagers:
    - static_configs:
        - targets: ["127.0.0.1:9093"]
```

## Typical mistakes

Copying the incident file without fixing the comparison. Titling the panel in another language. Calling the receiver guardia and the name something else. Leaving the scrape on port 9090. Writing the log path without the star. Delivering four files and forgetting promtail.yml.

## How to check

Each file contains its string: job_name: "academia", alert: AcademiaCaida, up{job="academia"} == 0, receiver: guardia, "title": "panel-academia", and __path__: /var/log/academia/*.log. With the real services, the target shows up, the alert stays quiet while up is 1, and a test line is found by job academia. If that search fails, the label or the path is not the one in the file you think you loaded.
