"""The words that themes.py reads a request with: the subjects of computing, what other fields say and what says nothing. Only data."""

# id | in Spanish | in English | other names | forum:tag | flags | parts of a wide subject | official documentation
# Flags: "vague" is a name with other meanings, so what is found must also speak of computers. "tool" goes with any other subject.
_TABLE = """
linux|Linux|Linux|gnu linux;lpic;lpic 1;lpic 2;lpic 3;lpi;linux essentials;lfcs;lfce;comptia linux+;linux+;distro linux;ubuntu;debian;almalinux;rocky linux;centos;fedora;arch linux;opensuse;suse;sles;alpine linux;linux mint;manjaro;cachyos;gentoo;pop os;kernel linux;linux kernel;cgroups;cron;crontab;grub;cloud init|unix:linux||bash,systemd,permissions,storage,ssh|linux
rhel|Red Hat Enterprise Linux|Red Hat Enterprise Linux|rhel;red hat;redhat;rhcsa;rhce;ex200;ex 200;ex294;ex 294;rhca;red hat certified|unix:rhel||systemd,selinux,storage,ansible|redhat
systemd|systemd|systemd|journalctl;journald;systemctl;systemd timers|unix:systemd|||systemd
permissions|Permisos de archivos|File permissions|permisos linux;permisos;chmod;chown;acl;file permission;sudo;sudoers;suid;sgid;capabilities|unix:permissions|vague||
selinux|SELinux|SELinux||unix:selinux|||redhat
apparmor|AppArmor|AppArmor||unix:apparmor|||apparmor
bash|Bash|Bash|shell script;shell scripting;shell;scripting en bash;linea de comandos;command line;terminal;zsh;fish shell;posix shell;bash scripting;jq;yq|unix:bash|vague||bash
awk|awk y sed|awk and sed|awk;sed;grep;expresiones regulares;regular expressions;regex|unix:awk|||gawk
ssh|SSH|SSH|openssh;sshd;scp;sftp;ssh keys|unix:ssh|||openssh
windows|Windows Server|Windows Server|windows;microsoft windows;windows 11;windows 10;wsl;wsl2;iis;intune;sccm;mecm;wsus;az 800;az 801|serverfault:windows-server-2019||active-directory,powershell|windows
active-directory|Active Directory|Active Directory|directorio activo;gpo;directivas de grupo;group policy|serverfault:active-directory|||windows
powershell|PowerShell|PowerShell|pwsh|serverfault:powershell|||powershell
macos|macOS|macOS|mac os;osx|superuser:macos|||
devops|DevOps|DevOps|dev ops;devsecops|devops:||cicd,containers,iac,monitoring,git|devops
sre|SRE|Site reliability engineering|site reliability;fiabilidad de sitios;slo;slos;sli;slis;error budgets;ingenieria de fiabilidad|||monitoring,logs,incidents|sre
platform|Ingeniería de plataformas|Platform engineering|platform engineer;platform engineers;ingeniero de plataforma;ingeniero de plataformas;ingeniera de plataformas;ingenieria de plataforma;internal developer platform;plataforma interna de desarrollo;backstage;platform team|||kubernetes,iac,cicd,gitops|platform
cicd|CI/CD|Continuous integration|ci cd;cicd;ci;cd;integracion continua;entrega continua;despliegue continuo;integracion y entrega continua;continuous delivery;continuous deployment;continuous integration and delivery;pipelines;pipeline ci;bitbucket pipelines;circleci;travis ci;teamcity;drone ci;woodpecker ci;tekton;buildkite;despliegue canary;blue green|devops:continuous-integration|vague|jenkins,gitlab,github-actions|github-actions,jenkins
jenkins|Jenkins|Jenkins|jenkinsfile|devops:jenkins|vague||jenkins
gitlab|GitLab|GitLab|gitlab ci;gitlab runner|devops:gitlab|||gitlab
github-actions|GitHub Actions|GitHub Actions|github workflows;github action|devops:github-actions|||github-actions
gitops|GitOps|GitOps|argocd;argo cd;fluxcd;flux cd;argo workflows;argo rollouts;flux|devops:argocd|||argocd
git|Git|Git|github;control de versiones;version control;gitea;forgejo;bitbucket;subversion;svn;mercurial;git rebase;git bisect|stackoverflow:git|vague||git
docker|Docker|Docker|dockerfile;docker compose;docker swarm;docker desktop;buildkit;rootless docker;docker certified associate|devops:docker|||docker
podman|Podman|Podman|quadlet;buildah;skopeo|unix:podman|||podman
containers|Contenedores|Containers|contenedor;container;contenedores linux;containerd;cri o;runc;oci containers;harbor;trivy|devops:containers|vague|docker,podman,kubernetes|docker,kubernetes
kubernetes|Kubernetes|Kubernetes|k8s;kubectl;k3s;k0s;rke2;microk8s;kind kubernetes;talos linux;rancher;cka;ckad;cks;kcna;kcsa;kubestronaut;minikube;calico;flannel;cert manager;external dns;kyverno;velero;crossplane;keda;knative;network policies|devops:kubernetes||helm,gitops,monitoring|kubernetes
openshift|OpenShift|OpenShift|okd;ex280;ex188;ex380;red hat openshift|devops:openshift|||openshift
helm|Helm|Helm|helm chart;helm charts|devops:helm|vague||helm
istio|Istio|Istio|service mesh;malla de servicios|devops:istio|||istio
ansible|Ansible|Ansible|awx;playbook ansible;ansible playbook;ansible tower;molecule;ansible galaxy;ansible automation platform|devops:ansible|vague||ansible
puppet|Puppet|Puppet|puppetlabs|devops:puppet|vague||puppet
terraform|Terraform|Terraform|terragrunt;terraform associate;hashicorp terraform;hcl|devops:terraform|||terraform
opentofu|OpenTofu|OpenTofu|tofu iac|devops:terraform|||opentofu
iac|Infraestructura como código|Infrastructure as code|iac;infraestructura codigo|devops:infrastructure-as-code||terraform,opentofu,ansible,pulumi|opentofu
automation|Automatización de sistemas|IT automation|automatizacion;automatizar;automation;automatizar tareas|devops:automation|vague|ansible,bash,python|ansible
aws|AWS|AWS|amazon web services;amazon aws;ec2;aws lambda;lambda aws;aws iam;vpc aws;eks;ecs;fargate;rds;dynamodb;cloudformation;aws cdk;cloudfront;route 53;route53;cloudwatch;sqs;sns;sagemaker;clf c02;clf c01;saa c03;saa c02;sap c02;soa c02;dva c02;dop c02;scs c02;ans c01;mls c01;dea c01;aif c01;aws cloud practitioner;cloud practitioner;aws solutions architect;solutions architect;aws sysops;aws developer;aws devops;aws certified|devops:amazon-web-services|||aws
azure|Microsoft Azure|Microsoft Azure|azure;az 104;az 900;az 204;az 305;az 400;az 500;az 700;sc 900;sc 200;sc 300;sc 400;dp 900;dp 203;dp 100;entra id;azure ad;aks;azure devops;bicep;arm templates;azure functions;cosmos db;blob storage;microsoft sentinel;azure sentinel;azure solutions architect|devops:azure|vague||azure
gcp|Google Cloud|Google Cloud|gcp;google cloud platform;gcloud;gcp ace;associate cloud engineer;cloud digital leader;professional cloud architect;gcp pca;professional data engineer;professional cloud devops engineer;professional cloud security engineer;gke;cloud run;bigquery;pub sub;vertex ai;cloud functions;google cloud certified|devops:google-cloud-platform|||gcp
openstack|OpenStack|OpenStack||serverfault:openstack|||openstack
cloud|Computación en la nube|Cloud computing|nube;cloud;la nube;cloud native;nube publica;nube privada;finops;digitalocean;hetzner;linode;oracle cloud;oci;alibaba cloud;comptia cloud+;cloud+;multicloud;multi cloud;hybrid cloud;nube hibrida|devops:cloud|vague|aws,azure,gcp,openstack|kubernetes
serverless|Serverless|Serverless|faas|devops:serverless|||
monitoring|Monitorización|Monitoring|monitorizar;monitoreo;monitorear;supervision de sistemas;alertas;alerting;nagios;icinga;checkmk;librenms;datadog;new relic;dynatrace;sentry;uptime kuma;netdata|devops:monitoring|vague|prometheus,grafana,logs,zabbix|prometheus
prometheus|Prometheus|Prometheus|promql;alertmanager;node exporter;victoriametrics;thanos;grafana mimir;mimir|devops:prometheus|vague||prometheus
grafana|Grafana|Grafana|loki;tempo;grafana tempo;grafana alloy;promtail;logql|devops:grafana|||grafana
logs|Registros y observabilidad|Observability|observabilidad;opentelemetry;otel;logging;trazas distribuidas;distributed tracing;elk;registros centralizados;jaeger;zipkin;fluentd;fluent bit;graylog;syslog|devops:logging|vague|monitoring|opentelemetry
elasticsearch|Elasticsearch|Elasticsearch|elastic search;kibana;logstash;elastic stack;filebeat;metricbeat|stackoverflow:elasticsearch|||elasticsearch
opensearch|OpenSearch|OpenSearch||stackoverflow:opensearch|||opensearch
incidents|Gestión de incidentes|Incident management|respuesta a incidentes;incident response||||sre
networking|Redes informáticas|Computer networks|redes;red;networking;computer networking;computer network;redes de computadoras;redes de ordenadores;tcp ip;tcp;ipv4;ipv6;subnetting;subredes;cidr;nat;arp;icmp;modelo osi;osi model;osi;snmp;netflow;ccna;ccst networking;comptia network+;network+;n10 009;n10 008;ubiquiti;unifi;arista;arista eos;network;networks|networkengineering:routing|vague|routing,vlan,dns,firewall,cisco|
routing|Enrutamiento|Routing|enrutamiento de redes;ospf;bgp;eigrp;mpls;router;routers;encaminamiento;frr;frrouting;vrf;sd wan|networkengineering:routing|||frr
vlan|VLAN y switching|VLAN and switching|vlan;vlans;switching;switches;conmutacion;spanning tree;stp;lacp;802.1q;vxlan;evpn|networkengineering:vlan|||
cisco|Cisco|Cisco|cisco ios;packet tracer;ccnp;ccie;ccnp enterprise;ccnp security;cisco asa;cisco ftd;ios xe;nx os|networkengineering:cisco|||
dns|DNS|DNS|bind9;bind dns;servidor dns;pi hole;unbound;coredns;adguard home;powerdns;dnssec;dns over https|serverfault:domain-name-system|||
dhcp|DHCP|DHCP|servidor dhcp;kea dhcp;dhcpv6|serverfault:dhcp|||
vpn|VPN|VPN|wireguard;openvpn;ipsec;tailscale;zerotier;headscale;cloudflare tunnel;vpn mesh|serverfault:vpn|||wireguard
opnsense|OPNsense|OPNsense||serverfault:opnsense|||opnsense
pfsense|pfSense|pfSense||serverfault:pfsense|||pfsense
firewall|Cortafuegos|Firewall|firewalls;iptables;nftables;firewalld;ufw;crowdsec;ngfw;fail2ban;check point;sophos;sonicwall|serverfault:firewall|||opnsense
fortigate|FortiGate|FortiGate|fortinet;fortios;fortigates;nse4;nse 4;nse5;nse 5;nse7;nse 7;fortimanager;fortianalyzer|networkengineering:fortinet|||fortigate
wifi|Redes wifi|Wi-Fi networks|wifi;wi fi;wireless|networkengineering:wireless|||
security|Seguridad informática|Computer security|seguridad;security;reversing;reverse engineering;ingenieria inversa;ciberseguridad;ciberseguridad defensiva;ciberseguridad ofensiva;defensive security;offensive security;comptia security;comptia security+;security+;sy0 701;sy0 601;cysa+;comptia cysa+;pentest+;comptia pentest+;casp+;comptia casp+;securityx;cybersecurity;cyber security;seguridad de la informacion;information security;infosec;blue team;red team;purple team;threat hunting;threat intelligence;cti;dfir;informatica forense;digital forensics;forense digital;analisis de malware;malware analysis;ingenieria inversa;reverse engineering;osint;zero trust;bug bounty;ctf;hacking;hacking etico;ethical hacking;pentesting;pentest;pruebas de penetracion;penetration testing;hacker;malware;nmap;kali;kali linux;metasploit;ghidra;radare2;hashcat;john the ripper;bloodhound;nessus;openvas;nuclei;falco;yara;edr;xdr;mitre att ck;mitre attack;oscp;osep;osed;ceh;cissp;cism;ccsp;gsec;gcih;gpen;giac;ejpt;ecppt;pnpt;cpts;cdsa;btl1;chfi;appsec;opa;open policy agent;auditoria de seguridad|security:network||web-security,hardening,cryptography,siem|owasp
web-security|Seguridad web|Web security|owasp;xss;inyeccion sql;sql injection;csrf;ssrf;idor;sqlmap;owasp top 10;burp suite;burpsuite;owasp zap;oswe;gwapt;cbbh;ewpt|security:web-application|||owasp
hardening|Endurecimiento de sistemas|System hardening|hardening;bastionado;bastionar|security:hardening|||
cryptography|Criptografía|Cryptography|cifrado;encryption;tls;ssl;mtls;pki;certificados digitales;let s encrypt;lets encrypt;certbot;gpg;pgp;x509|security:cryptography|||
siem|SIEM|SIEM|soc;soc analyst;analista soc;wazuh;splunk;suricata;snort;zeek;ossec;qradar;elastic siem;soar;thehive;misp;ids;ips;deteccion de intrusos;intrusion detection|security:siem|||wazuh
iam|Identidad y acceso|Identity and access management|iam;sso;oauth;oauth2;openid connect;oidc;jwt;keycloak;ldap;openldap;freeipa;authelia;authentik;okta;auth0;saml;kerberos;radius;tacacs+;rbac;abac;gestion de identidades;identity management|security:oauth|||keycloak
vault|HashiCorp Vault|HashiCorp Vault|vault;vault associate;gestion de secretos;secrets management;sops;bitwarden;keepass|devops:hashicorp-vault|vague||vault
databases|Bases de datos|Databases|base de datos;database;bbdd;bdd;sgbd;dba;modelado de datos;diseno de bases de datos;database design;bases de datos relacionales;relational databases;relational database;acid;base de datos de grafos;graph database;base de datos vectorial;vector database;cockroachdb;firebird;db2;sap hana|dba:database-design||sql,postgresql,mysql,nosql|postgresql
sql|SQL|SQL|lenguaje sql;consulta sql;consultas sql|dba:query|||postgresql
postgresql|PostgreSQL|PostgreSQL|postgres;psql;postgre;postgis;timescaledb;pgbouncer;patroni;pgvector|dba:postgresql|||postgresql
mysql|MySQL y MariaDB|MySQL|mysql;mariadb;percona;innodb|dba:mysql|||mariadb
sqlserver|SQL Server|SQL Server|mssql;t sql;tsql;microsoft sql server;dp 300|dba:sql-server|||
oracle|Oracle Database|Oracle Database|oracle;pl sql;plsql;base de datos oracle|dba:oracle|vague||
nosql|NoSQL|NoSQL|base de datos nosql;bases de datos nosql;memcached;couchdb;couchbase;qdrant;milvus;chromadb|dba:nosql||mongodb,redis|
mongodb|MongoDB|MongoDB|mongo|dba:mongodb|||mongodb
redis|Redis|Redis|valkey|stackoverflow:redis|||redis
kafka|Apache Kafka|Apache Kafka|kafka;redpanda;debezium;schema registry;apache pulsar|stackoverflow:apache-kafka|vague||kafka
rabbitmq|RabbitMQ|RabbitMQ|colas de mensajes;message queue;nats;activemq;zeromq;amqp;broker de mensajes|stackoverflow:rabbitmq|||rabbitmq
programming|Programación|Computer programming|programar;programming;codigo;coding;desarrollo de software;software development;software engineering;ingenieria de software;algoritmos;algorithms;estructuras de datos;data structures;aprender a programar;programacion orientada a objetos;object oriented programming;oop;poo;programacion funcional;functional programming;concurrencia;concurrency;compiladores;compilers;clean code;codigo limpio;principios solid;solid;refactoring|stackoverflow:algorithm|tool|python,javascript,java,git|
python|Python|Python|django;flask;fastapi;sqlalchemy;alembic;pydantic;python poetry;poetry python;asyncio;virtualenv|stackoverflow:python|vague tool||python
javascript|JavaScript|JavaScript|js;ecmascript;nodejs;node js;node;deno;bun;express js;expressjs;fastify;koa;hono;electron;npm;yarn;pnpm;webpack;vite;rxjs|stackoverflow:javascript|tool||javascript
typescript|TypeScript|TypeScript|ts;nestjs;prisma|stackoverflow:typescript|||typescript
react|React|React|reactjs;react js;next js;nextjs;redux;react router;remix;gatsby|stackoverflow:reactjs|vague||react
java|Java|Java|spring;spring boot;quarkus;micronaut;hibernate;jakarta ee;jvm;maven;apache maven;gradle;groovy;tomcat;apache tomcat;junit|stackoverflow:java|vague||java
csharp|C# y .NET|C# and .NET|c#;csharp;.net;dotnet;asp.net;blazor;entity framework;ef core;f#;fsharp;maui;linq|stackoverflow:c#|||dotnet
cpp|C++|C++|c++;cpp;stl;qt|stackoverflow:c++|||
clang|Lenguaje C|C programming language|C;lenguaje c;c language;programacion en c;programar en c;c programming;gcc;gdb;valgrind|stackoverflow:c|||
golang|Go|Go programming language|golang;go lang;Go;lenguaje go;programar en go;gin golang;fiber golang;goroutines;go modules|stackoverflow:go|||golang
rust|Rust|Rust programming language|rust;rustlang;lenguaje rust;cargo rust;tokio;axum;actix;tauri;rustc|stackoverflow:rust|vague||rust
php|PHP|PHP|laravel;symfony;composer php;codeigniter;cakephp|stackoverflow:php|||php
ruby|Ruby|Ruby programming language|ruby;ruby on rails;rails|stackoverflow:ruby|vague||ruby
rlang|R|R programming language|R;lenguaje r;rstudio;r studio;tidyverse;ggplot2;programacion en r;r programming|stackoverflow:r|tool||rlang
kotlin|Kotlin|Kotlin|jetpack compose;kotlin multiplatform;ktor|stackoverflow:kotlin|||kotlin
swift|Swift|Swift programming language|swift;swiftui;xcode|stackoverflow:swift|vague||swift
mobile|Desarrollo de apps móviles|Mobile app development|android;aplicaciones moviles;apps moviles;app movil;desarrollo android;desarrollo ios;desarrollo movil;mobile development;app development;flutter;react native;ios;ionic;expo|stackoverflow:android|||
web|Desarrollo web|Web development|desarrollo web;web;paginas web;pagina web;sitios web;html;html5;css;css3;html css;sass;scss;tailwind;tailwind css;tailwindcss;bootstrap;astro;htmx;alpinejs;alpine js;jquery;web components;responsive design;maquetacion web;accesibilidad web;wcag;frontend;front end;backend;back end;full stack;fullstack;diseno web;web design;programacion web|stackoverflow:html||javascript,apis,web-security|javascript
apis|APIs y HTTP|APIs and HTTP|api;apis;api rest;grpc;protobuf;rest api;apis rest;restful;http;https;graphql;openapi;swagger;soap;asyncapi;websockets;websocket;postman|stackoverflow:rest|||
webservers|Servidores web|Web servers|nginx;apache httpd;apache http server;apache2;apache;servidor web;web server;haproxy;envoy;keepalived;proxy inverso;reverse proxy;balanceo de carga;load balancing;traefik;cdn|serverfault:nginx|||nginx
wordpress|WordPress|WordPress|woocommerce|stackoverflow:wordpress|||wordpress
virtualization|Virtualización|Virtualization|virtualizar;kvm;hipervisor;hypervisor;maquinas virtuales;maquina virtual;virtual machine;virtual machines;virtualbox;qemu;libvirt;hyper v;hyperv;xen;xcp ng;nutanix;opennebula;harvester;vdi;citrix;bhyve|serverfault:virtualization||proxmox,vmware|
proxmox|Proxmox VE|Proxmox VE|proxmox;pve;proxmox backup server|serverfault:proxmox|||proxmox
vmware|VMware vSphere|VMware vSphere|vmware;vsphere;esxi;vcenter;nsx;vsan;vcp;vcp dcv;vmware workstation|serverfault:vmware-esxi|||
storage|Almacenamiento|Data storage|lvm;raid;zfs;openzfs;btrfs;ext4;xfs;nfs;smb;samba;discos linux;sistemas de archivos;file system;filesystem;file systems;nas;san;das;synology;truenas;qnap;glusterfs;longhorn;lustre;almacenamiento en bloque;block storage;fibre channel;cabina de almacenamiento;iscsi|serverfault:storage|vague|ceph,backup|
ceph|Ceph|Ceph|cephfs|serverfault:ceph|||ceph
backup|Copias de seguridad|Backup|copia de seguridad;backups;respaldo;respaldos;recuperacion ante desastres;recuperacion de desastres;disaster recovery;restic;borg backup;borgbackup;borg;kopia;bacula;bareos;veeam;duplicati;rclone;rsync;proxmox backup|serverfault:backup|vague||restic
s3|Almacenamiento de objetos|Object storage|s3;minio|serverfault:amazon-s3|||
sysadmin|Administración de sistemas|System administration|sysadmin;sysadmins;administrador de sistemas;administradora de sistemas;administradores de sistemas;administrar sistemas;administracion de servidores;administrar servidores;servidores;servidor;system administrator;systems administration;server administration;servers;server;sistemas;comptia server+;server+|serverfault:linux|vague|linux,windows,networking,monitoring|linux
os|Sistemas operativos|Operating systems|sistema operativo;operating system;sistemas operativos;operating systems;unix|unix:kernel||linux,windows,bsd|
hardware|Hardware de ordenadores|Computer hardware|montar un pc;montar pc;hardware;arquitectura de computadores;arquitectura de ordenadores;computer architecture;reparar ordenadores;comptia a+;bios;uefi||vague||
computing|Informática|Computer science|computacion;informatico;informaticos;informaticas;informatica basica;computer science;ciencias de la computacion;computing;ordenadores;ordenador|superuser:windows|tool|programming,networking,os,databases|
compliance|Normativa de seguridad|Security compliance|iso 27001;iso27001;iso 27002;iso27002;nist;nist csf;ens;nis2;grc;cisa;crisc;cis benchmarks;iso 27001 lead auditor;iso 27001 lead implementer;cumplimiento normativo;soc 2;pci dss;esquema nacional de seguridad|security:compliance|||
office|Ofimática|Office software|ofimatica;word;microsoft word;ms word;powerpoint;microsoft office;microsoft 365;m365;office 365;sharepoint;microsoft teams;exchange server;ms 900;ms 102;md 102;google workspace;libreoffice;outlook;access;microsoft access;ms access|superuser:microsoft-word|vague tool|excel|libreoffice
excel|Hojas de cálculo|Spreadsheets|excel;hoja de calculo;spreadsheet;libreoffice calc;google sheets|superuser:microsoft-excel|tool||
ai|Inteligencia artificial|Artificial intelligence|ia;ai;llm;llms;chatgpt;openai;claude ai;anthropic;ia generativa;inteligencia artificial generativa;generative ai;genai;gen ai;prompt engineering;prompts;rag;fine tuning;finetuning;lora;agentes ia;agentes de ia;ai agents;mcp;model context protocol;langchain;llamaindex;hugging face;huggingface;transformers;ollama;vllm;llama cpp;comfyui;stable diffusion;embeddings;vector databases;modelos de lenguaje;language models;ai 900;ai 102|ai:machine-learning|vague tool|machine-learning,python|
machine-learning|Aprendizaje automático|Machine learning|aprendizaje automatico;ml;deep learning;aprendizaje profundo;redes neuronales;neural networks;neural network;computer vision;vision por computador;vision artificial;nlp;procesamiento del lenguaje natural;natural language processing;reinforcement learning;aprendizaje por refuerzo;scikit learn;pytorch;tensorflow;keras;xgboost;lightgbm;opencv;mlops;mlflow;kubeflow;onnx|datascience:machine-learning|tool|python,data-science|scikit
data-science|Ciencia de datos|Data science|analisis de datos;data analysis;data analytics;analitica de datos;pandas;polars;numpy;scipy;matplotlib;seaborn;plotly;jupyter;jupyterlab;ciencia de los datos;visualizacion de datos;data visualization;power bi;tableau;looker;metabase;apache superset;superset;business intelligence;comptia data+;data+;big data|datascience:pandas|tool|python,sql|
data-engineering|Ingeniería de datos|Data engineering|etl;elt;data engineer;data warehouse;data lake;lakehouse;data pipeline;data pipelines;airflow;apache airflow;spark;apache spark;pyspark;dbt;snowflake;databricks;apache iceberg;delta lake;hadoop;apache hadoop;hive;apache hive;trino;presto;dagster;prefect;great expectations;apache flink;flink;apache parquet;parquet;apache beam;apache nifi|datascience:etl||sql,python,kafka|
itil|ITIL|IT service management|itsm;gestion de servicios ti;itil 4;itil foundation;itil 4 foundation;itil v4;cobit||||
testing|Pruebas de software|Software testing|testing;qa;qa automation;test unitarios;pruebas unitarias;unit testing;pruebas de integracion;integration testing;pruebas de carga;load testing;pruebas e2e;end to end testing;selenium;pytest;jest;vitest;cypress;playwright;appium;jmeter;locust;sonarqube;tdd;behavior driven development;cucumber testing;istqb|stackoverflow:unit-testing|vague||
architecture|Arquitectura de software|Software architecture|microservicios;microservices;patrones de diseno;design patterns;clean architecture;arquitectura hexagonal;hexagonal architecture;ddd;domain driven design;diseno guiado por dominio;event driven;arquitectura orientada a eventos;arquitecturas orientadas a eventos;cqrs;sistemas distribuidos;distributed systems;uml;diseno de sistemas;togaf;arquitectura de sistemas;system design|stackoverflow:design-patterns||apis,containers|
agile|Metodologías ágiles|Agile software development|agile;scrum;kanban;metodologia agil;metodologias agiles;agile scrum;jira;confluence;psm i;psm 1;scrum master;product owner|devops:agile|vague||
iot|Internet de las cosas|Internet of things|iot;domotica;home assistant;smart home;mqtt;esphome;zigbee;zigbee2mqtt;lorawan|arduino:iot|||home-assistant
blockchain|Blockchain|Blockchain|bitcoin;cadena de bloques;ethereum;smart contracts;web3;solidity;hyperledger|stackoverflow:blockchain|||
gamedev|Desarrollo de videojuegos|Video game development|videojuegos;crear videojuegos;unity;unreal engine;opengl;vulkan;shaders;sdl2;pygame;bevy;game development|stackoverflow:unity-game-engine|||
vim|Vim|Vim|neovim;nvim;vimscript|unix:vim|||vim
emacs|Emacs|Emacs|org mode;elisp;emacs lisp|unix:emacs|||emacs
bsd|BSD y FreeBSD|BSD and FreeBSD|bsd;freebsd;openbsd;netbsd;pf firewall|unix:freebsd|||freebsd
nixos|Nix y NixOS|Nix and NixOS|nixos;nix;nixpkgs;home manager|unix:|vague||nixos
ebpf|eBPF|eBPF|bpf;bpftrace;xdp|stackoverflow:ebpf|||ebpf
tmux|tmux|tmux|terminal multiplexer|unix:tmux|||tmux
wireshark|Wireshark y análisis de red|Wireshark and packet analysis|wireshark;tcpdump;tshark;analisis de paquetes;packet capture|stackoverflow:wireshark|||wireshark
mikrotik|MikroTik|MikroTik|routeros;mtcna;mtcre;mtcwe|networkengineering:|||mikrotik
juniper|Juniper Networks|Juniper Networks|juniper;junos;jncia;jncis;jncip|networkengineering:|vague||
palo-alto|Palo Alto Networks|Palo Alto Networks|palo alto;pan os;pcnsa;pcnse|serverfault:firewall|||
netbox|NetBox|NetBox|ipam;dcim|serverfault:|||netbox
cloudflare|Cloudflare|Cloudflare|cloudflare workers;cloudflare pages;cloudflare zero trust|serverfault:cloudflare|||cloudflare
lxc|LXC y Incus|LXC and Incus|lxc;lxd;incus;contenedores lxc|serverfault:lxc|||incus
kustomize|Kustomize|Kustomize||stackoverflow:kustomize|||kustomize
cilium|Cilium|Cilium|hubble cilium|stackoverflow:cilium|||cilium
linkerd|Linkerd|Linkerd||stackoverflow:linkerd|||linkerd
chef|Chef Infra|Chef Infra|chef;chef infra;chef automate;inspec|devops:|vague||
saltstack|SaltStack|SaltStack|salt;saltstack;saltproject|serverfault:|vague||saltstack
pulumi|Pulumi|Pulumi||stackoverflow:pulumi|||pulumi
packer|Packer|Packer|hashicorp packer|devops:|vague||packer
vagrant|Vagrant|Vagrant|hashicorp vagrant|devops:|vague||vagrant
zabbix|Zabbix|Zabbix||serverfault:zabbix|||zabbix
sqlite|SQLite|SQLite|sqlite3|stackoverflow:sqlite|||sqlite
duckdb|DuckDB|DuckDB||stackoverflow:duckdb|||duckdb
clickhouse|ClickHouse|ClickHouse||stackoverflow:clickhouse|||clickhouse
cassandra|Apache Cassandra|Apache Cassandra|cassandra;apache cassandra;scylladb|stackoverflow:cassandra|vague||cassandra
neo4j|Neo4j|Neo4j|cypher neo4j|stackoverflow:neo4j|||neo4j
influxdb|InfluxDB|InfluxDB||stackoverflow:influxdb|||influxdb
supabase|Supabase|Supabase||stackoverflow:supabase|||supabase
firebase|Firebase|Firebase|firestore|stackoverflow:firebase|||firebase
vue|Vue.js|Vue.js|vue;vuejs;vue js;nuxt;nuxtjs;nuxt js;pinia|stackoverflow:vue.js|||vue
angular|Angular|Angular|angularjs|stackoverflow:angular|vague||angular
svelte|Svelte|Svelte|sveltekit|stackoverflow:svelte|||svelte
dart|Dart|Dart|dart lang;dart programming;lenguaje dart|stackoverflow:dart|vague||dart
scala|Scala|Scala|scala lang;akka;zio|stackoverflow:scala|vague||scala
perl|Perl|Perl|perl5;raku|stackoverflow:perl|||perl
lua|Lua|Lua|luajit|stackoverflow:lua|||lua
elixir|Elixir y Erlang|Elixir and Erlang|elixir;erlang;phoenix framework;otp erlang|stackoverflow:elixir|vague||elixir
haskell|Haskell|Haskell|ghc|stackoverflow:haskell|||haskell
clojure|Clojure|Clojure|clojurescript|stackoverflow:clojure|||clojure
ocaml|OCaml|OCaml||stackoverflow:ocaml|||ocaml
julia|Julia|Julia|julialang;lenguaje julia|stackoverflow:julia|vague tool||julia
assembly|Ensamblador|Assembly language|ensamblador;assembly;asm;x86;x86 64;arm assembly;risc v;riscv|stackoverflow:assembly|vague||
wasm|WebAssembly|WebAssembly|webassembly;wasm;wasi|stackoverflow:webassembly|||wasm
cobol|COBOL|COBOL||stackoverflow:cobol|||
fortran|Fortran|Fortran||stackoverflow:fortran|tool||
ada|Lenguaje Ada|Ada programming language|ada;ada programming;lenguaje ada;gnat|stackoverflow:ada|vague||
zig|Zig|Zig|ziglang;lenguaje zig|stackoverflow:zig|vague||zig
nim|Nim|Nim|nimlang|stackoverflow:nim|vague||
caddy|Caddy|Caddy|caddy server|serverfault:|vague||caddy
drupal|Drupal|Drupal||stackoverflow:drupal|||drupal
vscode|Visual Studio Code|Visual Studio Code|vs code;vscode;visual studio code|stackoverflow:visual-studio-code|||vscode
k6|k6|k6|grafana k6|stackoverflow:k6|||k6
make|Make y CMake|Make and CMake|makefile;gnu make;cmake;bazel;meson|stackoverflow:makefile|||make
embedded|Sistemas embebidos|Embedded systems|sistemas embebidos;embedded systems;embedded;firmware;rtos;freertos;stm32;esp32;esp8266|stackoverflow:embedded|||
godot|Godot|Godot|godot engine|stackoverflow:godot|vague||godot
erp|ERP y CRM|ERP and CRM|erp;sap;sap abap;abap;odoo;salesforce;dynamics 365;crm|stackoverflow:sap|vague||
latex|LaTeX|LaTeX|tex;bibtex;overleaf|stackoverflow:latex|||
typst|Typst|Typst|||||typst
markdown|Markdown|Markdown|commonmark;mdx|stackoverflow:markdown|||
"""

# Names that are also everyday words. Alone they count only when the rest of the request is about computers too, or there is no rest.
_DOUBLE = frozenset("switching switches backstage typescript backup backups red redes shell terminal container containers nube contenedor contenedores puppet vault helm rust ruby swift react oracle kafka spark node storage servers server network networks "
                    "routers router automatizacion automatizar automation testing codigo hardware sistemas agile alertas lambda registros permisos web unity rag soc access word spring cd windows switches seguridad security elk flask bash prompts pipelines tcp "
                    "nix flux harbor calico flannel rancher bicep tempo arista solid bun yarn electron prisma tokio rails bootstrap astro apache harvester samba longhorn san borg transformers tableau superset snowflake hive parquet prefect playwright cypress locust juniper chef salt packer vagrant cassandra angular dart scala elixir julia assembly ada zig nim caddy godot erp crm".split())

# The subjects that are not about computers, in families. Two of the same family make one course.
_FAMILY = [frozenset(x.split()) for x in """
cooking homebrew coffee chemistry agriculture
gardening biology agriculture outdoors
photo video graphicdesign movies fashion
sound music video movies theatre
diy woodworking metalwork crafts architecture
diy electronics mechanics architecture
crafts woodworking metalwork chemistry fashion graphicdesign history
music electronics sound physics woodworking dance theatre
mechanics metalwork electronics physics bicycles aviation
biology outdoors pets agriculture
math stats physics chemistry biology astronomy electronics datascience geography ai science
science history philosophy health gardening agriculture outdoors pets
history philosophy literature religion geography politics latin languages movies
history photo architecture geography travel electronics
economics money law business politics math stats
languages literature writing travel latin education
fitness outdoors bicycles health psychology dance
health biology chemistry psychology pets beauty parenting education
economics biology math psychology
crafts mechanics fashion electronics
boardgames math stats
geography architecture outdoors aviation physics
music sound architecture
theatre crafts beauty
chess boardgames magic math
theatre dance music literature movies writing magic
electronics arduino raspberrypi 3dprinting it
arduino raspberrypi diy gardening
3dprinting graphicdesign crafts metalwork mechanics architecture
arduino music sound crafts theatre
cooking biology
geography agriculture biology
math stats datascience ai it
psychology philosophy education parenting business
graphicdesign writing literature business fashion beauty psychology biology architecture
travel geography outdoors photo
astronomy photo outdoors geography
""".strip().splitlines()]

# Useful next to anything: accounts for carpenters, English for cooks, the law of photography.
_ANYWHERE = frozenset("languages law money business stats math writing history ai datascience psychology education physics chemistry biology photo".split())

# Fields that some subjects of computing go with by themselves.
_KIN = {"excel": "money business stats", "office": "money business writing", "lilypond": "music sound", "supercollider": "music sound", "praat": "languages sound music", "octave": "math electronics physics", "fontforge": "graphicdesign", "typst": "writing graphicdesign", "latex": "writing graphicdesign education", "agile": "business psychology", "itil": "business", "web": "business graphicdesign writing photo", "wordpress": "business writing photo graphicdesign", "gamedev": "physics math music writing graphicdesign sound video literature history", "programming": "music sound graphicdesign math",
        "security": "law psychology business", "compliance": "law business", "iam": "law", "iot": "diy electronics gardening arduino raspberrypi", "computing": "law business psychology history", "git": "writing", "storage": "photo video", "hardware": "electronics", "databases": "business", "mobile": "business graphicdesign",
        "cryptography": "math law money", "blockchain": "money law economics", "architecture": "business", "os": "history", "wifi": "electronics", "networking": "electronics",
        "markdown": "writing graphicdesign education", "erp": "business money", "embedded": "electronics arduino raspberrypi", "godot": "physics math music writing graphicdesign sound video"}

# Another meaning, and the field that has it. Beside any other field, the program is meant.
_SENSE = {"backstage": "theatre music dance movies", "kafka": "literature philosophy history movies", "red": "outdoors crafts pets boardgames", "redes": "outdoors crafts pets business", "puppet": "crafts literature", "swift": "music literature", "ruby": "crafts", "shell": "crafts outdoors cooking", "react": "chemistry psychology",
          "contenedor": "business gardening diy", "contenedores": "business gardening diy", "container": "business gardening", "containers": "business gardening", "windows": "woodworking diy", "rust": "diy mechanics crafts", "word": "writing literature languages", "spring": "gardening history", "cd": "music sound",
          "codigo": "law", "nube": "literature photo", "access": "law", "seguridad": "law business health", "security": "law business health", "automation": "business", "registros": "law history music", "permisos": "law", "vault": "history", "helm": "outdoors", "sistemas": "business", "terminal": "travel",
          "nix": "languages", "flux": "physics electronics diy", "harbor": "outdoors travel", "calico": "pets crafts", "flannel": "fashion crafts", "rancher": "agriculture", "bicep": "fitness health",
          "tempo": "music dance", "arista": "math graphicdesign", "solid": "physics chemistry woodworking", "bun": "cooking", "yarn": "crafts", "electron": "physics chemistry electronics",
          "prisma": "physics math photo", "tokio": "travel geography", "rails": "travel woodworking mechanics", "bootstrap": "stats math", "astro": "astronomy", "apache": "history aviation",
          "harvester": "agriculture", "samba": "dance music", "longhorn": "agriculture pets", "san": "religion history travel", "borg": "literature movies", "transformers": "movies electronics",
          "tableau": "chess theatre graphicdesign", "superset": "fitness math", "snowflake": "outdoors", "hive": "outdoors agriculture", "parquet": "woodworking diy", "prefect": "history education",
          "playwright": "theatre literature movies writing", "cypress": "gardening biology", "locust": "biology agriculture", "juniper": "homebrew cooking gardening", "chef": "cooking",
          "salt": "cooking chemistry", "packer": "business outdoors", "vagrant": "history literature", "cassandra": "history literature", "angular": "physics math", "dart": "fitness boardgames",
          "scala": "music", "elixir": "cooking homebrew health", "julia": "history literature", "assembly": "diy woodworking mechanics politics", "ada": "history law", "caddy": "fitness", "godot": "theatre literature"}

# Words of each field besides the ones the forums already know.
_MORE = {
    "cooking": "gelato heladeria helados pintxos despiece ahumados pho broth gastronomia pasteles panaderia masa levadura cocinero cocineros chef chefs hornear galletas bizcocho cupcakes croissant empanadas tortilla croquetas gazpacho vegano vegana vegan vegetariana barbacoa bbq grill parrilla tapas mermelada conservas curry ramen noodles bagel sourdough pastry knife cuchillos helado helados ice-cream",
    "woodworking": "carpintero carpinteros carpenter carpentry muebles mueble furniture marqueteria torneado lijar serrar barnizar barniz joinery", "crafts": "taxidermia taxidermy curtiduria tanning letterpress ropework emplomadas macrame tejer punto patchwork quilting papiroflexia encuadernacion joyeria jewelry bisuteria jabones velas scrapbooking amigurumi weaving tapiz fieltro costurera sastre patronaje confeccion",
    "diy": "fontanero fontaneria pladur azulejos alicatar pintar paredes soldar electricidad plumber roofing tejados", "gardening": "jardinero jardineros huertos rosales orquideas suculentas cactus riego hidroponia gardener orchids",
    "music": "hurdy gurdy guitarrista violonchelo cello flauta trompeta trumpet clarinete bajo ableton composicion partituras jazz flamenco blues rap reggaeton canciones songwriting sintetizadores synth orquesta opera coro",
    "dance": "dancing claque baile bailar danza dance ballet salsa bachata tango swing sevillanas", "fitness": "patinaje skating slackline slacklining rowing crossfit maraton marathon boxeo boxing karate judo taekwondo jiu-jitsu natacion swimming futbol football soccer baloncesto basketball tenis tennis padel golf surf surfing skate esgrima meditacion estiramientos",
    "health": "nutricion nutrition dieta dietas diet primeros auxilios enfermeria nursing medicina medicine farmacologia pharmacology fisioterapia physiotherapy odontologia masaje masajes massage salud health sueno embarazo pregnancy",
    "psychology": "psicologia psychology terapia therapy autoestima ansiedad anxiety mindfulness neurociencia neuroscience sociologia sociology pedagogia pedagogy", "religion": "biblia bible religion teologia theology budismo buddhism islam cristianismo cristiana tarot astrologia astrology horoscopo",
    "business": "marketing emprender emprendimiento emprendedor emprendedores startup startups ventas sales liderazgo leadership negociacion negotiation recursos humanos rrhh gestion proyectos management seo publicidad advertising branding ecommerce comercio logistica logistics",
    "money": "trading bolsa acciones stocks forex criptomonedas ahorrar contable contables tax nominas irpf iva presupuesto presupuestos seguros", "law": "legal juridico abogado abogados lawyer constitucion constitution penal laboral rgpd gdpr oposiciones",
    "history": "arqueologia archaeology vikingos vikings aztecas incas mayas renacimiento renaissance napoleon franquismo faraones pharaohs edad geografia geography genealogia genealogy mitologia mythology", "philosophy": "platon aristoteles nietzsche kant estoicismo stoicism socrates logica",
    "literature": "novelas novels quijote cervantes shakespeare poemas poems leer lectura", "writing": "escribir redaccion redactar ortografia gramatica grammar cuentos storytelling periodismo journalism blogging", "latin": "latin griego greek",
    "physics": "relatividad relativity electromagnetismo electromagnetism newton nuclear", "chemistry": "quimico molecula moleculas reacciones organica", "biology": "bioinformatica bioinformatics ecologia ecology microbiologia microbiology celulas cells evolucion evolution botanica botany zoologia zoology aves birds setas mushrooms ornitologia",
    "math": "matematica aritmetica arithmetic ecuaciones equations derivadas integrales fracciones fractions", "astronomy": "constelaciones constellations cosmologia cosmology universo universe estrellas stars", "electronics": "transistores resistencias pcb osciloscopio microcontroladores microcontrollers robotica robotics drones dron drone",
    "photo": "fotografiar lightroom revelado", "graphicdesign": "dibujo dibujar drawing pintura painting acuarela watercolor oleo ilustracion illustration animacion animation blender logotipos logos canva comic comics manga caligrafia calligraphy lettering", "video": "youtube youtuber filmar editing",
    "movies": "cine cinema peliculas films filmmaking guiones actuacion acting teatro theatre", "mechanics": "mecanica coches cars motos carburador frenos brakes mecanico mecanicos", "bicycles": "bicicletas bikes", "travel": "guia turistica backpacking turista", "outdoors": "montana supervivencia survival bushcraft caza hunting buceo diving vela sailing navegacion kayak nudos knots apicultura beekeeping",
    "pets": "caballos horses caballo horse equitacion veterinaria veterinary cachorro puppy canina canino felina peluqueria peces loros hamster tortugas", "parenting": "bebes babies ninos lactancia embarazada", "boardgames": "domino backgammon mahjong dungeons magia magic trucos", "homebrew": "vinos wines cata enologia destilar cocteles cocktails cocteleria cervezas brewing sidra", "coffee": "espresso latte",
    "english": "ielts toefl b2", "french": "delf", "japanese": "kanji jlpt hiragana", "spanish": "dele", "german": "goethe", "chinese": "hsk", "russian": "ruso russian", "arabic": "arabe arabic", "catalan": "catalan euskera gallego valenciano", "korean": "coreano korean",
}

# Everyday words that also belong to a hobby. Next to a computer subject they are only words: "running docker in production".
_WEAK = frozenset("running correr engine motor planta plantas plants plant republica audio video sound sonido mezcla correr guerra war lens camara edad guia logica punto organica cells stars acciones bajo proyectos gestion management sales leer lectura grill rap magic "
                  "navegacion vela nuclear evolucion evolution fraccion composicion leyes swing universo universe editing presupuesto migracion reacciones english ingles spanish espanol animacion animation humanos recursos sueno salud health mol b2 tax seguros laboral legal".split())

# What somebody wants to do, how long, how hard: never what the course is about.
_ASIDE = frozenset("""dame dadme damelo ponme hazme haz busca buscame encuentra necesitaria querria gustaria quisiera enseñame ensename enseñar explicame explica preparame prepara preparar preparacion preparacion montame monta montar crea creame genera generame estudiar estudio repasar repaso dominar profundizar iniciarme iniciacion introduccion empezando
curso cursos cursillo course courses tutorial tutoriales tutorials clase clases lecciones lesson lessons master taller workshop bootcamp temario apuntes manual libro libros book books material recursos guia guias guide guides video videos formacion training carrera
principiante principiantes beginner beginners novato novatos dummies torpes facil sencillo rapido rapida intermedio intermediate avanzado avanzada advanced experto expertos expert experta basico basica basicos basicas basic basics nivel level cero scratch completo completa complete intensivo crash
hora horas hour hours dia dias day days semana semanas week weeks mes meses month months minutos minutes 2024 2025 2026 2027
practica practicas practico practicos practical practice ejercicios ejercicio exercises ejemplos examples laboratorios laboratorio labs lab teoria theory proyecto proyectos reales real verdad funciona funcionan works instalado instalada installed
examen examenes exam exams certificacion certificaciones certificado certification certifications certificarme certified titulo oficial official oposicion oposiciones entrevista interview
ingeniero ingeniera ingenieros engineer engineers engineering administrador administradora administradores analistas analysts admin admins administrator tecnico tecnica technician developer developers desarrollador desarrolladora desarrolladores programador programadora especialista specialist profesional profesionales professional consultor analista arquitecto junior senior
fundamentos fundamentals conceptos concepts cosas things stuff tema temas topic mundo world moderno moderna modern actual gratis free online urgente porfavor favor please hola hello gracias thanks trabajo work job empresa hijo hija jefe casa quiero quiere queremos quieren necesito want wants need give teach recomiendame recomienda recommend something anything useful interesting interesante today hoy ok buenas tardes noches dias just pick whatever right now popular enough well same time vez da igual sea certificate certificados final itinerario cubra covering cohesive build path learning desarrollo domestico domestica casero casera caseros mantenimiento maintenance
je veux un une cours facile pour debutants apprendre avec les des du vull curs per aprendre alguna cosa amb sobre
tipo version versiones entorno entornos environment nuevo nueva nuevos new mejores best buenas buenos good uso usos administracion administration administrar busco bueno buena interesante interesting nuevas util utiles useful tarde tardes manana weekend finde weekend help now love would could ameno amena corto cortito short idea ideas qualsevol fer cap setmana voudrais suivre cours quelconque moment configuracion configurar configuration instalar instalacion install installation herramientas tools""".split())

# Whom it is for: "SQL para analistas", "TypeScript para gente que ya sabe JavaScript". It narrows nothing that can be looked for.
_PEOPLE = frozenset("""gente personas persona quien quienes alguien people person someone somebody those who equipo equipos team teams adultos adults mayores seniors ninos kids children jovenes teenagers estudiantes students alumnos profesores teachers empresas pymes
ingenieros ingenieras ingeniero ingeniera engineers engineer administradores administradoras administrador administradora administrators admins analistas analista analysts developers developer desarrolladores programadores programmers tecnicos tecnico technicians principiantes beginners novatos dummies torpes profesionales professionals freelancers autonomos""".split())

# Relatives of a trade that say nothing by themselves.
_PLAIN = frozenset("artesanal custom customize personalizadas domesticas funciones consultas natural locally assembly digital vertical profiles express modules running manager managing relational doctorales grandes punteiro reparar reparacion tempering limiting scripts templates started progresion antigua limitar".split())

_SPOKEN = {code: frozenset(words.split()) for code, words in {
    "es": "el los las una para con del por como que en es y de la un su al se", "en": "the and of to for with is this in on how your you a an from by",
    "fr": "le les des une est pour avec dans sur du et au vous nous ce qui d l la en", "de": "der die das und ist mit fur ein eine von zu den im auf wie nicht ich mochte einen machen kurs", "it": "il che per con una sono della di e gli nel come alla un vorrei corso qualcosa",
    "pt": "nao uma com os as da do em voce e para na no um ao", "nl": "het een van voor met op de en niet zijn", "other": "og att och som pa til av jest nie sie na bir ve icin"}.items()}

# The most asked for, so that it does not depend on an encyclopaedia that may not answer.
_ENGLISH = dict(x.split(":") for x in """pan:bread queso:cheese cocina:cooking masa:dough tarta:cake pasteleria:pastry reposteria:baking carne:meat pescado:fish verduras:vegetables arroz:rice sopa:soup postres:desserts guitarra:guitar bateria:drums violin:violin flauta:flute canto:singing musica:music
solfeo:solfege baile:dance danza:dance fotografia:photography dibujo:drawing pintura:painting acuarela:watercolor ceramica:pottery costura:sewing ganchillo:crochet bordado:embroidery punto:knitting macrame:macrame carpinteria:woodworking madera:wood muebles:furniture fontaneria:plumbing bricolaje:DIY
electricidad:electricity electronica:electronics jardineria:gardening huerto:garden bonsai:bonsai cerveza:beer vino:wine cafe:coffee té:tea ajedrez:chess historia:history filosofia:philosophy economia:economics contabilidad:accounting derecho:law matematicas:mathematics estadistica:statistics fisica:physics
quimica:chemistry biologia:biology astronomia:astronomy anatomia:anatomy psicologia:psychology nutricion:nutrition ingles:English frances:French aleman:German italiano:Italian japones:Japanese escritura:writing poesia:poetry literatura:literature cine:cinema teatro:theatre natacion:swimming ciclismo:cycling
senderismo:hiking escalada:climbing pesca:fishing perros:dogs perro:dog gatos:cats caballos:horses mecanica:mechanics coche:car motos:motorcycles viajes:travel roma:Rome grecia:Greece egipto:Egypt romana:Roman italiana:Italian nocturna:night casero:homemade principiantes:beginners marketing:marketing""".split())
