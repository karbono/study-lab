"""What an exercise can look at besides Linux: network equipment, firewalls, databases, Windows and clouds.

Courses only declare data. A look is one read-only order in the language of its platform, and it is
checked here against what that platform allows before it is stored and again before it is sent.
Three ways to reach a platform: its own SSH, the protocol of its database, or a program on a
connected Linux machine.

What was seen never leaves this server: the page gets passed or not, a number, or a fixed word such as
«other-value». Even so, what usually holds a password is not asked for.
"""
import datetime
from decimal import Decimal, InvalidOperation
import json
import re
import shlex

_HOSTS = r"(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|127\.0)\.\d{1,3}\.\d{1,3}|192\.0\.2\.\d{1,3}|198\.51\.100\.\d{1,3}|203\.0\.113\.\d{1,3}"
# What may follow a pipe: it only makes the answer shorter.
_FILTER = r"(?:\s*\|\s*(?:include|exclude|begin|section|match|except|find|count|no-more|grep|i|inc|json|display (?:set|json|xml|inheritance)|as (?:json|yaml|table))(?: [^|]{1,120})?){0,3}"


def _look(verbs):
    return re.compile(rf"(?i)(?:{verbs})(?: [^|]{{1,240}})?{_FILTER}")


def _net(name,group,verbs,version,enrol="",ping="",key="",send="",auth="key",free="",note="",wrap="{}",leave="exit",user="study",exact=False):
    """key: which of our keys it accepts. send: orders that go first when it only talks to a terminal. exact: nothing may follow, because a shell would take it."""
    look = re.compile(f"(?:{verbs})") if exact else _look(verbs)
    return dict(name=name,group=group,reach="ssh",look=look,ping=re.compile(ping.replace("HOST",f"(?:{_HOSTS})")) if ping else None,version=version,enrol=enrol,
                key=key,send=send,auth=auth,free=free,note=note,wrap=wrap,leave=leave,user=user,port=22)


# A Get- verb does not promise anything: Get-WindowsUpdateLog writes a file and Get-Content reads any. Only these, and only these parameters.
_CMDLETS = ("Get-(?:ComputerInfo|Service|Process|HotFix|Date|TimeZone|ExecutionPolicy|Volume|Disk|Partition|PhysicalDisk|StoragePool|VirtualDisk|Acl|LocalUser|LocalGroup|LocalGroupMember|EventLog|WinEvent|CimInstance|"
            "NetIPAddress|NetIPConfiguration|NetIPInterface|NetAdapter|NetRoute|NetNeighbor|NetTCPConnection|NetUDPEndpoint|NetConnectionProfile|NetLbfoTeam|NetNat|NetFirewallRule|NetFirewallProfile|NetFirewallPortFilter|"
            "DnsClientServerAddress|DnsClientCache|DnsServerZone|DnsServerResourceRecord|DnsServerForwarder|DhcpServerInDC|DhcpServerv4(?:Scope|Lease|Reservation|OptionValue|ExclusionRange)|"
            "AD(?:User|Group|GroupMember|Computer|OrganizationalUnit|Domain|Forest|DomainController|PrincipalGroupMembership|DefaultDomainPasswordPolicy|FineGrainedPasswordPolicy|ReplicationSite|ReplicationSubnet|ReplicationPartnerMetadata|Trust|ServiceAccount)|"
            "GPO|GPInheritance|SmbShare|SmbShareAccess|SmbSession|ScheduledTask|ScheduledTaskInfo|WindowsFeature|Website|WebBinding|WebAppPoolState|IISSite|VM|VMSwitch|VMNetworkAdapter|Cluster|ClusterNode|ClusterGroup|ClusterResource|"
            "MpComputerStatus|MpPreference|PSDrive|Module|Command)|Test-(?:NetConnection|Connection|Path)|Resolve-DnsName")
_NEAR = re.compile(rf"(?i)localhost|{_HOSTS}|\d{{1,5}}|[a-z][a-z0-9-]{{0,62}}|(?:[a-z0-9-]{{1,63}}\.)+(?:lab|test|local|lan|internal|example|invalid)|(?:[a-z0-9-]{{1,63}}\.)*example\.(?:com|net|org)")
_PARAMS = set("-name -displayname -identity -property -properties -addressfamily -interfacealias -interfaceindex -interfacetype -computername -targetname -scopeid -zonename -rrtype -type -server -port -state -localport -remoteport -protocol "
              "-enabled -direction -action -profile -driveletter -disknumber -group -member -count -logname -newest -entrytype -maxevents -id -classname -namespace -recursive -searchbase -searchscope -taskname -taskpath -vmname "
              "-path -pathtype -policystore -quiet -target -all -listavailable -includemanagementtools -destinationprefix -ipaddress -hostname -informationlevel".split())
_CISCO_KEY = """configure terminal
username {user} privilege 15 secret {secret}
ip ssh version 2
ip ssh pubkey-chain
 username {user}
  key-string
{rsa_lines}
  exit
 exit
exit
end
write memory"""
_FORTI = """config system accprofile
    edit "study-lab"
        set cli-get enable
        set cli-show enable
        set secfabgrp read
        set ftviewgrp read
        set authgrp read
        set sysgrp read
        set netgrp read
        set loggrp read
        set fwgrp read
        set vpngrp read
        set utmgrp read
        set wifi read
    next
end
config system admin
    edit "{user}"
        set accprofile "study-lab"
        set vdom "root"
        set password "{secret}"
        set ssh-public-key1 "{ed25519}"
    next
end"""
_JUNOS = """configure
set system login class study-lab permissions [ view view-configuration ]
set system login class study-lab allow-commands "^ping [0-9.]+ count [1-5]$"
set system login user {user} class study-lab authentication ssh-ed25519 "{ed25519}"
commit and-quit"""

PLATFORMS = {
    # ---- firewalls ----
    "fortios":_net("Fortinet FortiGate","firewall","get|show|show full-configuration","get system status",_FORTI,r"execute ping HOST",key="ed25519",free="https://docs.fortinet.com/product/fortigate-private-cloud",
                   note="vdom",leave=""),
    "panos":_net("Palo Alto PAN-OS","firewall","show|test (?:security-policy-match|nat-policy-match|routing)","show system info",
                 'configure\nset mgt-config users {user} permissions role-based superreader yes\nset mgt-config users {user} public-key {rsa_base64}\ncommit\nexit',r"ping count [1-5] host HOST",key="rsa",
                 send="set cli scripting-mode on\nset cli pager off\n"),
    "opnsense":_net("OPNsense / pfSense","firewall",r"pfctl -s ?(?:rules|nat|info|states|Tables|Interfaces|timeouts|all|r|n|i|s)|pfctl -vvsr|ifconfig|netstat -(?:rn|an|i)|sockstat|service -e|uname(?: -a)?|cat /etc/version|cat /usr/local/opnsense/version/core",
                    "uname -a",auth="password",free="https://opnsense.org/download/",user="study",note="shell",exact=True),
    "checkpoint":_net("Check Point Gaia","firewall","show","show version all",auth="password",user="admin",ping=r"ping -c [1-5] HOST",free="https://www.checkpoint.com/try-our-products/"),
    # ---- switches and routers ----
    "cisco-ios":_net("Cisco IOS / IOS-XE","network","show","show version",_CISCO_KEY,r"ping HOST(?: source \S{1,40})?",key="rsa",free="https://www.netacad.com/cisco-packet-tracer",note="paper"),
    "cisco-nxos":_net("Cisco Nexus NX-OS","network","show","show version","configure terminal\nusername {user} password {secret} role network-operator\nusername {user} sshkey {rsa}\nend\ncopy running-config startup-config",
                      r"ping HOST(?: count [1-5])?",key="rsa",free="https://developer.cisco.com/site/sandbox/"),
    "junos":_net("Juniper Junos","network","show","show version",_JUNOS,r"ping HOST count [1-5]",key="ed25519",wrap="{} | no-more"),
    "arista-eos":_net("Arista EOS","network","show","show version","configure\nusername {user} privilege 15 role network-operator secret {secret}\nusername {user} ssh-key {ed25519}\nend\nwrite memory",
                      r"ping HOST(?: repeat [1-5])?",key="ed25519"),
    "mikrotik":_net("MikroTik RouterOS","network",r"/[a-z0-9/ -]{2,80} (?:print|export)|/export","/system resource print",
                    '/user group add name=study-lab policy=ssh,read,test\n/user add name={user} group=study-lab password="{secret}"\n/user ssh-keys add user={user} key="{rsa}"',
                    r"/(?:tool )?ping (?:address=)?HOST count=[1-5]",key="rsa",free="https://help.mikrotik.com/docs/spaces/ROS/pages/18350234/Cloud+Hosted+Router+CHR"),
    "vyos":_net("VyOS","network","show","show version","configure\nset system login user {user} authentication public-keys study-lab type ssh-ed25519\nset system login user {user} authentication public-keys study-lab key {ed25519_base64}\ncommit\nsave\nexit",
                r"ping HOST count [1-5]",key="ed25519",wrap="/opt/vyatta/bin/vyatta-op-cmd-wrapper {}",free="https://vyos.net/get/nightly-builds/"),
    "srlinux":_net("Nokia SR Linux","network","show|info","show version",auth="password",user="admin",free="https://learn.srlinux.dev/"),
    "aruba-cx":_net("HPE Aruba CX","network","show","show version",auth="password",user="admin"),
    "comware":_net("HPE Comware / H3C","network","display","display version",auth="password",send="screen-length disable\n",leave="quit",user="admin"),
    "huawei-vrp":_net("Huawei VRP","network","display","display version",auth="password",send="screen-length 0 temporary\n",leave="quit",user="admin"),
    "dell-os10":_net("Dell SmartFabric OS10","network","show","show version",auth="password",user="admin"),
    "network":_net("","network","show|get|display","show version",auth="password",user="admin",note="other"),
    # ---- Windows ----
    "windows":_net("Windows Server / Active Directory","system",rf"(?:{_CMDLETS})","Get-ComputerInfo OsName",
                   "Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0\nStart-Service sshd; Set-Service sshd -StartupType Automatic\n"
                   # An account without rights over the machine. A domain controller has no local accounts, and the newest versions only let one group in.
                   "$p = ConvertTo-SecureString '{secret}' -AsPlainText -Force\n"
                   "if ((Get-CimInstance Win32_ComputerSystem).DomainRole -ge 4) { New-ADUser -Name '{user}' -SamAccountName '{user}' -AccountPassword $p -Enabled $true }\n"
                   "else { New-LocalUser -Name '{user}' -Password $p; Add-LocalGroupMember -SID S-1-5-32-545 -Member '{user}' }\n"
                   "net localgroup \"OpenSSH Users\" {user} /add 2>$null",
                   auth="password",note="rights",wrap='powershell -NoProfile -NonInteractive -Command "{}"',free="https://www.microsoft.com/evalcenter"),
}
# ---- databases ----
_SQL = dict(group="database",reach="sql",auth="password",enrol="",note="",ping=None,key="",send="",wrap="{}",leave="")
PLATFORMS.update({
    "postgresql":dict(_SQL,name="PostgreSQL",port=5432,user="postgres",version="select version()",free="",
                      enrol="create role {user} login password '{secret}';\ngrant pg_read_all_data to {user};"),
    "mysql":dict(_SQL,name="MySQL / MariaDB",port=3306,user="root",version="select version()",free="",
                 enrol="create user '{user}'@'%' identified by '{secret}';\ngrant select, show view on *.* to '{user}'@'%';"),
    "mssql":dict(_SQL,name="Microsoft SQL Server",port=1433,user="sa",version="select @@version",free="https://learn.microsoft.com/sql/linux/quickstart-install-connect-docker"),
    "oracle":dict(_SQL,name="Oracle Database",port=1521,user="system",version="select banner from v$version",free="https://www.oracle.com/database/free/"),
    "mongodb":dict(_SQL,name="MongoDB",port=27017,user="",version="version",free=""),
    "redis":dict(_SQL,name="Redis / Valkey",port=6379,user="",version="INFO server",free=""),
})


def _tool(name,group,verbs,flags="",words=""):
    return dict(name=name,group=group,reach="tool",look=re.compile(rf"(?:{verbs})(?: .{{1,240}})?"),flags=set(flags.split()),ping=None,words=words)


# What can be listed in each cloud. Only names of things: with any word before «list», «delete list» would pass too.
_AZURE = ("account|ad|user|group|sp|app|acr|repository|aks|nodepool|appservice|plan|webapp|functionapp|backup|vault|policy|container|containerapp|env|cosmosdb|deployment|disk|"
          "image|snapshot|vm|vmss|extension|lock|monitor|activity-log|alert|metrics|autoscale|diagnostic-settings|log-analytics|workspace|network|vnet|subnet|peering|nsg|rule|public-ip|nic|lb|probe|"
          "frontend-ip|address-pool|application-gateway|route-table|route|vnet-gateway|vpn-connection|private-endpoint|private-dns|dns|zone|record-set|a|aaaa|cname|mx|txt|link|nat|gateway|bastion|firewall|"
          "provider|redis|resource|role|assignment|definition|sql|server|db|mysql|postgres|mariadb|flexible-server|firewall-rule|storage|blob|share|queue|table|eventhubs|servicebus|namespace|topic|subscription|tag|identity")
_GCLOUD = ("addresses|alpha|app|artifacts|backend-services|backups|beta|bigtable|builds|clusters|compute|config|configurations|container|databases|dataproc|disks|dns|docker|filestore|firewall-rules|"
           "folders|forwarding-rules|functions|health-checks|iam|images|instance-groups|instance-templates|instances|jobs|keyrings|keys|kms|logging|logs|machine-types|managed|managed-zones|metrics|"
           "monitoring|dashboards|policies|networks|node-pools|objects|operations|organizations|peerings|projects|pubsub|record-sets|redis|regions|repositories|revisions|roles|routers|nats|routes|run|"
           "scheduler|secrets|service-accounts|services|sinks|snapshots|spanner|sql|ssl-certificates|storage|buckets|subnets|subscriptions|target-pools|topics|triggers|url-maps|users|versions|vpn-tunnels|vpn-gateways|workflows|zones")


# ---- programs of a connected Linux machine ----
PLATFORMS.update({
    "frr":_tool("FRRouting","network","show"),
    "kubernetes":_tool("Kubernetes","system",r"get|describe|rollout status|auth can-i|top|api-resources|version","-n --namespace -o --output -l --selector -A --all-namespaces --field-selector --sort-by --no-headers -c --show-labels"),
    "aws":_tool("AWS","cloud",r"(?!eks get-token|kms get-parameters-for-import|iam get-credential-report)(?:ec2|iam|rds|elbv2|route53|cloudwatch|autoscaling|eks|ecs|sns|sqs|cloudformation|dynamodb|kms) (?:describe|list|get)-[a-z0-9-]+|s3api (?:list|head)-[a-z0-9-]+|s3api get-bucket-[a-z0-9-]+|s3api get-object-acl|s3 ls|sts get-caller-identity",
                "--query --output --region --filters --max-items --bucket --user-name --role-name --group-name --policy-arn --instance-ids --vpc-ids --subnet-ids --group-ids --stack-name --db-instance-identifier --names --table-name --cluster --name --topic-arn --queue-url"),
    "azure":_tool("Microsoft Azure","cloud",rf"(?:(?:{_AZURE}) ){{1,4}}(?:list|show)","--query --output -o --resource-group -g --name -n --vnet-name --nsg-name --server --location -l"),
    "gcloud":_tool("Google Cloud","cloud",rf"(?!.*\b(?:jobs|workflows|triggers) run\b)(?:(?:{_GCLOUD}) ){{1,4}}(?:list|describe)","--format --filter --project --region --zone --limit --global"),
    # Local programs. They are capabilities of the Linux machine, not equipment to enrol.
    "docker":_tool("Docker","system","ps"),
    "git":_tool("Git","system","log"),
    "helm":_tool("Helm","system","list"),
    "tofu":_tool("OpenTofu","system","version"),
    "storage":_tool("Storage","system","lsblk"),
})
# Languages a program check can run. bash is the files capability, not a platform.
LANGS = ("python","node","go","c","java","julia")
# A database can also be asked on the Linux machine that runs it, without any password.
LOCAL = ("postgresql","mysql","mongodb","redis")
# Their recipe makes an account that could change things too. The page says so.
FULL = ("cisco-ios","vyos")
GROUPS = ("firewall","network","database","system","cloud")
CAPS = tuple(PLATFORMS)
REACH = {k:x["reach"] for k,x in PLATFORMS.items()}


# ---- what may be asked ----
_BAD = re.compile(r"[\x00-\x1f\x7f`;<>\\$]|&&?")
_SQL_START = re.compile(r"(?i)(?:select|show|with|values|describe|explain (?!analy))\b")
_SQL_WRITES = re.compile(r"(?i)--|/\*|#|\b(?:into|insert|update|delete|merge|replace into|drop|alter|create|truncate|grant|revoke|copy|call|exec(?:ute)?|do|shutdown|kill|backup|restore|dbcc|deny|reconfigure|bulk|lock|vacuum|analyze|set|begin|commit|rollback|"
                         r"outfile|dumpfile|load_file|load_extension|sleep|pg_sleep\w*|benchmark|waitfor|get_lock|dblink\w*|pg_read\w*|pg_ls\w*|pg_stat_file|lo_\w+|pg_terminate\w*|pg_cancel\w*|pg_reload\w*|pg_rotate\w*|"
                         r"pg_switch\w*|pg_promote|pg_logical\w*|pg_create\w*|pg_drop\w*|pg_advisory\w*|pg_stat_reset\w*|\w+_to_xml\w*|loread|lowrite|use|pg_authid|pg_shadow|pg_user_mappings?|mysql\s*\.\s*(?:user|global_priv)|next\s+value|authentication_string|sql_logins|password_hash|set_config|nextval|setval|xp_\w+|sp_\w+|openrowset|openquery|opendatasource|utl_\w+|dbms_\w+|httpuritype|sys_exec|sys_eval)\b")
# «show grants» writes the hash of the password in MariaDB, and the list of processes the queries of others.
_MYSQL_SHOW = re.compile(r"(?i)show (?:(?:full|extended|global|session) )*(?:tables|databases|schemas|columns|fields|index(?:es)?|keys|triggers|events|table status|open tables|variables|status|(?:storage )?engines|plugins|collation|"
                         r"character set|charset|privileges|function status|procedure status|warnings|errors)\b.*")
# The catalogs that a query may read. The others keep passwords: of accounts, of subscriptions, of servers linked to this one.
_PG_CATALOGS = set("""pg_catalog pg_tables pg_views pg_matviews pg_indexes pg_class pg_namespace pg_attribute pg_attrdef pg_index pg_constraint pg_type pg_enum pg_proc pg_roles pg_user pg_group pg_auth_members pg_database pg_settings pg_extension
pg_available_extensions pg_locks pg_tablespace pg_sequences pg_sequence pg_trigger pg_policies pg_policy pg_depend pg_description pg_rules pg_rewrite pg_am pg_publication pg_publication_tables pg_replication_slots pg_partitioned_table pg_inherits
pg_language pg_collation pg_timezone_names pg_temp pg_toast pg_default pg_global pg_monitor pg_read_all_data pg_write_all_data pg_read_all_settings pg_read_all_stats""".split())
_HIDDEN = re.compile(r"(?i)conninfo|\bmysql\s*\.|\bsyslogins\b|\bsql_logins\b|\bprocesslist\b|\bperformance_schema\b|\bpg_stat_(?:activity|statements)\b|\bdm_exec_(?:sql|input|text|query)\w*|\bg?v_?\$sql\w*|\b(?:dba|all|user|cdb)_(?:hist_)?sql\w*|\b(?:user|link)\$|passphrase")
# What information_schema tells about the tables and who may use them. Not what others are doing, nor the options of a linked server.
_INFORMATION = set("""tables columns schemata statistics key_column_usage table_constraints referential_constraints constraint_column_usage constraint_table_usage check_constraints views view_table_usage routines parameters triggers
engines character_sets collations partitions sequences domains events table_privileges column_privileges schema_privileges user_privileges usage_privileges role_table_grants role_column_grants applicable_roles enabled_roles administrable_role_authorizations""".split())
# What each server tells about itself. Only these: its settings and views may also hold passwords, orders and data of others.
_PG_SETTINGS = set("""server_version server_version_num server_encoding client_encoding port listen_addresses max_connections superuser_reserved_connections shared_buffers work_mem maintenance_work_mem
effective_cache_size temp_buffers wal_level wal_buffers max_wal_size min_wal_size max_wal_senders max_replication_slots hot_standby synchronous_commit fsync full_page_writes archive_mode checkpoint_timeout
checkpoint_completion_target autovacuum autovacuum_max_workers autovacuum_naptime random_page_cost seq_page_cost effective_io_concurrency max_worker_processes max_parallel_workers max_parallel_workers_per_gather
log_min_duration_statement log_statement logging_collector log_connections log_disconnections log_destination ssl password_encryption timezone datestyle search_path statement_timeout lock_timeout deadlock_timeout
idle_in_transaction_session_timeout default_transaction_isolation transaction_isolation transaction_read_only in_recovery jit shared_preload_libraries data_checksums block_size row_security""".split())
_MSSQL_SYS = set("""tables objects all_objects columns all_columns schemas databases database_files master_files indexes index_columns key_constraints foreign_keys foreign_key_columns check_constraints default_constraints
types views procedures parameters triggers partitions allocation_units filegroups data_spaces stats stats_columns identity_columns computed_columns sequences synonyms server_principals database_principals
database_role_members server_role_members database_permissions server_permissions configurations availability_groups availability_replicas database_mirroring dm_db_index_usage_stats dm_db_partition_stats
dm_db_missing_index_details dm_db_missing_index_groups dm_db_missing_index_group_stats dm_db_file_space_usage dm_db_log_space_usage dm_os_wait_stats dm_os_performance_counters dm_os_sys_info dm_os_sys_memory
dm_os_memory_clerks dm_tran_locks dm_hadr_availability_replica_states dm_hadr_database_replica_states""".split())
_ORACLE_VIEWS = set("""tables tab_columns tab_cols views indexes ind_columns constraints cons_columns users roles role_privs sys_privs tab_privs col_privs objects sequences synonyms triggers segments extents free_space
data_files temp_files tablespaces ts_quotas profiles tab_statistics ind_statistics tab_partitions pdbs procedures directories recyclebin""".split())
_ORACLE_V = set("""version instance database pdbs containers tablespace datafile tempfile log logfile archived_log sysstat system_event sga sgainfo pgastat option license lock transaction undostat recovery_file_dest
asm_diskgroup asm_disk nls_parameters timezone_names""".split())
_MYSQL_SECRET = ("report_password","report_user","init_connect","init_slave","init_replica","init_file")
_REDIS = re.compile(r"(?i)(?:GET|TTL|TYPE|EXISTS|STRLEN|LLEN|LRANGE|LINDEX|HGET|HGETALL|HLEN|SCARD|SMEMBERS|SISMEMBER|ZCARD|ZRANGE|ZSCORE|XLEN|DBSIZE|INFO|MEMORY USAGE)(?: [\w:.*@-]{1,120}){0,4}|CONFIG GET (?:maxmemory|maxmemory-policy|appendonly|save)")
_MONGO = re.compile(r"(count|find|indexes|collections|version)(?: ((?i:(?!system\.))[A-Za-z_][\w.-]{0,80})(?: (\{.{0,500}\}))?)?")
# aws also reads a file with fileb://
_FILE = re.compile(r"(?i)fileb?:")
_KUBE_OUT = re.compile(r"(?:json|yaml|wide|name|(?:jsonpath|custom-columns)=.*)")
# A query may only call what is known to do nothing else. Some functions change things even inside a read-only transaction.
_WORDS = set("""in values over and or not on as from where exists any some all union except intersect minus select by having when then else case using filter group with materialized limit offset top partition between like ilike is distinct
lateral recursive join apply rollup cube sets interval return array row""".split())
_CALLS = _WORDS|set("""count sum avg min max coalesce nullif round floor ceil ceiling abs mod power sqrt exp ln log log10 pi sign trunc greatest least grouping
length len char_length character_length octet_length datalength lower upper initcap trim ltrim rtrim btrim substring substr left right replace concat concat_ws position strpos instr locate charindex patindex lpad rpad reverse split_part
substring_index translate ascii char chr space stuff quotename quote_ident quote_literal string_split string_to_array array_to_string find_in_set field elt regexp_replace regexp_match regexp_matches regexp_like regexp_substr regexp_count regexp_instr md5 hex
to_char to_date to_timestamp to_number date time datetime timestamp date_trunc date_part extract now age year month week weekday quarter day dayname monthname dayofweek dayofmonth dayofyear hour minute second datediff timestampdiff timestampadd
date_add date_sub adddate subdate dateadd datepart datename eomonth datefromparts getdate getutcdate sysdate sysdatetime curdate curtime current_date current_time current_timestamp localtimestamp utc_timestamp date_format time_format str_to_date
unix_timestamp from_unixtime last_day add_months months_between make_date make_interval justify_days
cast convert try_cast try_convert try_parse parse format isnull ifnull nvl nvl2 decode if iif
numeric decimal number varchar varchar2 nvarchar nchar character bpchar float bit binary varbinary signed unsigned
row_number rank dense_rank ntile lag lead first_value last_value nth_value percent_rank cume_dist percentile_cont percentile_disc mode stddev stddev_pop stddev_samp stdev stdevp variance var_pop var_samp var varp corr
bool_and bool_or every bit_and bit_or string_agg array_agg group_concat listagg json_agg jsonb_agg json_object_agg jsonb_object_agg json_arrayagg json_objectagg json_build_object jsonb_build_object json_build_array jsonb_build_array json_object json_array
json_extract json_value json_query json_unquote json_contains json_length json_keys json_type json_valid isjson openjson json_extract_path json_extract_path_text jsonb_extract_path jsonb_extract_path_text json_array_elements jsonb_array_elements
json_array_elements_text jsonb_array_elements_text json_array_length jsonb_array_length json_typeof jsonb_typeof json_object_keys jsonb_object_keys json_each jsonb_each json_each_text jsonb_each_text row_to_json to_json to_jsonb jsonb_pretty
array_length array_position cardinality unnest generate_series host network masklen family broadcast netmask text inet_aton inet_ntoa to_tsvector to_tsquery plainto_tsquery phraseto_tsquery websearch_to_tsquery ts_rank similarity
version current_database current_schema current_schemas current_user session_user database schema user db_name db_id object_id object_name object_schema_name schema_name type_name col_name serverproperty databasepropertyex is_srvrolemember is_rolemember
is_member has_perms_by_name suser_sname user_name sys_context has_table_privilege has_schema_privilege has_database_privilege has_column_privilege has_any_column_privilege has_sequence_privilege has_function_privilege pg_has_role pg_get_userbyid
pg_get_constraintdef pg_get_indexdef pg_get_viewdef pg_get_functiondef pg_get_triggerdef pg_get_expr pg_get_partkeydef pg_get_serial_sequence pg_get_function_identity_arguments pg_size_pretty pg_relation_size pg_total_relation_size
pg_table_size pg_indexes_size pg_database_size pg_tablespace_size pg_is_in_recovery pg_postmaster_start_time pg_encoding_to_char pg_table_is_visible current_setting obj_description col_description format_type to_regclass to_regrole to_regtype""".split())
# SQL Server takes several statements without a semicolon.
_MSSQL_WRITES = re.compile(r"(?i)\b(?:disable|enable|checkpoint|raiserror|declare|writetext|updatetext|readtext|revert|receive|send|while|if|goto|print|save|throw|deallocate)\b")
_ROS_WORDS = {"detail","terse","brief","compact","verbose","hide-sensitive","without-paging","count-only","stats","stats-detail","value-list"}
_LINE = re.compile(r"[^\x00-\x1f\x7f]{1,300}")


# Read-only looks at programs on the Linux machine. The generic flag list is too open for these.
_HOST_LOOK = ("docker","git","helm","tofu","storage")
_TOKEN = re.compile(r"[A-Za-z0-9][\w.:@+/-]{0,160}")
_MOUNT = re.compile(r"/[\w./-]{0,160}")
_DEV = re.compile(r"/dev/[\w./-]{1,80}")


def _split(text):
    try:
        return shlex.split(text)
    except ValueError:
        raise ValueError("Invalid look") from None


def _refuse(words):
    """Nothing here may read an arbitrary file, change server or run a helper."""
    for w in words:
        if ".." in w.split("/") or _FILE.search(w) or w.startswith(("@","http:","https:")):
            raise ValueError("Only orders that show something")


def _take(words,flags,valued):
    """(positionals,). A flag that is not listed is refused, including the ones that write or connect elsewhere."""
    pos,i = [],0
    while i<len(words):
        w = words[i]
        if w.startswith("-"):
            base = w.split("=",1)[0]
            if base not in flags:
                raise ValueError("Only orders that show something")
            if "=" in w:
                _refuse([w.split("=",1)[1]])
            if base in valued and "=" not in w:
                i += 1
                if i>=len(words) or words[i].startswith("-"):
                    raise ValueError("Only orders that show something")
                _refuse([words[i]])
            i += 1
            continue
        _refuse([w])
        pos.append(w)
        i += 1
    return pos


def _token(word,device=False):
    if device and _DEV.fullmatch(word):
        return
    if _TOKEN.fullmatch(word) and not word.startswith("/") and ".." not in word.split("/"):
        return
    if _MOUNT.fullmatch(word) and ".." not in word.split("/"):
        return
    raise ValueError("Only orders that show something")


# What a container, a network or a volume is and how it is doing. Its variables and options may hold passwords.
_INSPECT = re.compile(r"\{\{\s*(?:json\s+)?\.(?:Id|Name|Created|Image|Driver|Scope|Mountpoint|Internal|RestartCount|Os|Architecture|Size|RepoTags|Mounts|Containers|IPAM\.Config"
                      r"|State\.(?:Status|Running|Paused|Restarting|OOMKilled|ExitCode|StartedAt|FinishedAt|Health\.Status)"
                      r"|Config\.(?:Image|User|WorkingDir|Hostname|ExposedPorts)|HostConfig\.(?:NetworkMode|RestartPolicy(?:\.Name)?|Memory|NanoCpus|ReadonlyRootfs|Privileged|PortBindings)"
                      r"|NetworkSettings\.(?:Ports|IPAddress))\s*\}\}")


# The columns of a list. The order of a container and its labels may hold passwords too.
_COLUMNS = re.compile(r"(?!\s*json\s*$)(?:table )?(?:[\w\s:,;|/.@-]|\{\{\s*\.(?:ID|Image|Names?|Status|State|Ports|Networks|Mounts|Size|RunningFor|CreatedAt|CreatedSince|Repository|Tag|Digest|Driver|Scope|Internal|Mountpoint)\s*\}\})+")


def _docker(text):
    # -H and --context would talk to another daemon. -f/--file would read a compose file.
    flags = {
        "ps": {"-a","--all","-q","--quiet","-n","--last","-f","--filter","--format","-l","--latest","-s","--size"},
        "images": {"-a","--all","-q","--quiet","--filter","--format","--digests","--no-trunc"},
        "inspect": {"-f","--format","--type","-s","--size"},
        "network ls": {"-q","--quiet","--filter","--format","--no-trunc"},
        "network inspect": {"-f","--format","-v","--verbose"},
        "volume ls": {"-q","--quiet","--filter","--format"},
        "volume inspect": {"-f","--format"},
        "compose ls": {"-a","--all","-q","--quiet","--filter","--format"},
        "port": set(),
        "top": set(),
    }
    valued = {"-n","--last","--filter","--format","-f","--type"}
    words = _split(text)
    _refuse(words)
    if words[:1] and words[0].startswith("-") or any(w.split("=",1)[0] in ("-H","--host","--context","--config","--file") or w.startswith("--kube") for w in words):
        raise ValueError("Only orders that show something")
    # The verb is the first word: what is added to the order below depends on it.
    pos = _take(words,set().union(*flags.values()),valued)
    for verb,need in (("network ls",0),("network inspect",1),("volume ls",0),("volume inspect",1),("compose ls",0),
                      ("ps",0),("images",0),("inspect",1),("port",1),("top",1)):
        parts = verb.split()
        if pos[:len(parts)]==parts:
            extra = pos[len(parts):]
            if verb=="port" and not 1<=len(extra)<=2 or verb=="top" and len(extra)!=1 or verb.endswith("inspect") and not 1<=len(extra)<=4 or verb in ("ps","images") and extra or verb.endswith("ls") and extra:
                break
            if any(w.split("=",1)[0] not in flags[verb] for w in words if w.startswith("-")):
                break
            for w in extra:
                _token(w)
            if any((w.split("=",1)[1] if "=" in w else words[i+1]) not in _DESCRIBES for i,w in enumerate(words) if w.split("=",1)[0]=="--type"):
                break
            if verb.endswith("inspect"):
                # Without a shape it never goes as it is: shell() turns it into a closed list of fields (_describe), with no variables,
                # options, labels or orders in it.
                for i,w in enumerate(words):
                    base,given,shape = w.partition("=")
                    if base not in ("-f","--format"):
                        continue
                    # «json» alone is the whole answer: there must be a known field, and nothing else in braces.
                    shape = shape if given else words[i+1]
                    if not _INSPECT.search(shape) or "{{" in _INSPECT.sub("",shape):
                        raise ValueError("Only orders that show something")
            for i,w in enumerate(words):
                base,given,shape = w.partition("=")
                if base=="--format" and not verb.endswith("inspect") and not _COLUMNS.fullmatch(shape if given else words[i+1]):
                    raise ValueError("Only orders that show something")
            return text
    raise ValueError("Only orders that show something")


def _git(text):
    """-c, --output, --ext-diff, --textconv and alias would run or write something."""
    flags = {
        "log": {"--oneline","-n","--max-count","--all","--graph","--decorate","--stat","--name-only","--name-status","--pretty","--format","--abbrev-commit","--branches","--tags","--remotes","--author","--grep","--since","--until","--first-parent","--reverse","--date","--no-color","--color","-p","--patch","-s","--no-patch","--shortstat","--numstat"},
        "show": {"--stat","--name-only","--name-status","--format","--pretty","--oneline","--no-patch","-s","--no-color","--color","-p","--patch"},
        "branch": {"-a","--all","-r","--remotes","-v","--verbose","--list","--contains","--no-color","--color","--sort"},
        "tag": {"-l","--list","-n","--contains","--sort","--no-color"},
        "status": {"-s","--short","-b","--branch","--porcelain","-u","--untracked-files","--no-color","--ignored"},
        "diff": {"--stat","--name-only","--name-status","--numstat","--cached","--staged","--no-color","--color","--shortstat","--summary"},
        "ls-files": {"--stage","-s","--cached","--deleted","--modified","--others","-o","--exclude-standard","-z","--full-name"},
        "rev-parse": {"--verify","--short","--abbrev-ref","--show-toplevel","--is-inside-work-tree","--quiet","--symbolic-full-name"},
        "cat-file": {"-t","-s","-p","-e","--batch-check"},
    }
    valued = {"-n","--max-count","--pretty","--format","--author","--grep","--since","--until","--date","--contains","--sort"}
    words = _split(text)
    _refuse(words)
    for w in words:
        base = w.split("=",1)[0]
        if w=="-c" or (w.startswith("-c") and not w.startswith("--")) or base in ("--output","--ext-diff","--textconv","--exec-path","--git-dir","--work-tree","-C","--namespace","--super-prefix","--upload-pack","--follow-symlinks","--filters","--filter","--config","--config-env","--exec") or base.startswith("--config") or w=="alias" or base.startswith("--output"):
            raise ValueError("Only orders that show something")
    # In tag the number of -n goes attached: a loose word there would be the name of a tag.
    if any(a=="-n" and not re.fullmatch(r"[0-9]{1,4}",b) for a,b in zip(words,words[1:])):
        raise ValueError("Only orders that show something")
    # The addresses of `remote -v` come without their user and password: shell() takes them out before anything is compared.
    pos = _take(words,{"-v","--verbose","--",*set().union(*flags.values())}|{f"-{n}" for n in range(1,100)},valued)
    if pos==["remote"]:
        if any(w.startswith("-") and w.split("=",1)[0] not in ("-v","--verbose") for w in words):
            raise ValueError("Only orders that show something")
        if not any(w.split("=",1)[0] in ("-v","--verbose") for w in words):
            raise ValueError("Only orders that show something")
        return text
    # Before the order, -p means something else.
    if not pos or pos[0] not in flags or words[0]!=pos[0]:
        raise ValueError("Only orders that show something")
    if any(w.startswith("-") and w!="--" and not re.fullmatch(r"-\d{1,4}",w) and w.split("=",1)[0] not in flags[pos[0]] for w in words):
        raise ValueError("Only orders that show something")
    # branch and tag with a name create it. An absolute path makes diff read outside the repo.
    if pos[0] in ("branch","tag") and len(pos)!=1:
        raise ValueError("Only orders that show something")
    for w in pos[1:]:
        if w.startswith("/"):
            raise ValueError("Only orders that show something")
        _token(w)
    return text


def _helm(text):
    flags = {"-n","--namespace","-a","--all","--all-namespaces","-o","--output","-l","--selector","--filter","--max","--date","--reverse","--revision","-q","--quiet","--no-headers","--time-format","--deployed","--failed","--pending","--uninstalled","--superseded"}
    valued = {"-n","--namespace","-o","--output","-l","--selector","--filter","--max","--revision","--time-format"}
    words = _split(text)
    _refuse(words)
    if any(w.startswith("--kube") or "kubeconfig" in w.lower() for w in words):
        raise ValueError("Only orders that show something")
    pos = _take(words,flags,valued)
    # In another format, «status» carries the values and the manifests.
    if pos[:1]==["status"] and any(w.split("=",1)[0] in ("-o","--output") or w.startswith("-o") for w in words):
        raise ValueError("Only orders that show something")
    good = pos==["list"] or len(pos)==2 and pos[0] in ("status","history")
    if not good:
        raise ValueError("Only orders that show something")
    # Not «get values»: they are what was given when installing, passwords included.
    for w in pos[1:]:
        _token(w)
    return text


def _tofu(text):
    """state list/show, output and version. -chdir and -state would point at another directory or file."""
    words = _split(text)
    _refuse(words)
    if words[:1] and words[0].startswith("-") or any(w.startswith(("-chdir","-state","-var","-backend","-plugin","-target")) or w in ("apply","destroy","console","login","plan","import","taint","untaint") for w in words):
        raise ValueError("Only orders that show something")
    # `output NAME` would show a sensitive value: shell() asks the list first, and does not go on if that one is marked.
    # Neither -json nor -raw: they write in clear what the project marks as sensitive.
    pos = _take(words,{"-no-color"},set())
    good = pos==["version"] or pos==["output"] or len(pos)==2 and pos[0]=="output" and bool(re.fullmatch(r"[A-Za-z_][\w-]{0,80}",pos[1])) or pos==["state","list"] or len(pos)==3 and pos[:2]==["state","show"]
    if not good:
        raise ValueError("Only orders that show something")
    for w in pos:
        if w not in ("version","output","state","list","show"):
            if not re.fullmatch(r"[A-Za-z0-9][\w.:@+/\[\]-]{0,160}",w) or w.startswith("/") or ".." in w.split("/"):
                raise ValueError("Only orders that show something")
    return text


def _storage(text):
    """Only the inspections named for storage. swapon without --show would turn swap on."""
    words = _split(text)
    _refuse(words)
    if not words:
        raise ValueError("Only orders that show something")
    head,rest = words[0],words[1:]
    if head=="lsblk":
        pos = _take(words,{"-a","-b","-d","-e","-f","-J","-l","-n","-o","-p","-P","--fs","--json","--list","--nodeps","--output","--paths","--pairs","--noheadings","--bytes"},{"-o","--output","-e"})
        if pos and pos[0]=="lsblk" and all(_DEV.fullmatch(w) or _MOUNT.fullmatch(w) for w in pos[1:]):
            return text
    if head in ("blkid","df","findmnt"):
        allowed = {"blkid":{"-o","-s","-t"},"df":{"-h","-T","-P","-t","--output","-x"},"findmnt":{"-A","-l","-n","-t","-o","--json","--df","--real","--fstab","--mtab"}}[head]
        valued = {"-o","-s","-t","-x","--output"}
        pos = _take(words,allowed,valued)
        if pos and pos[0]==head and all(_MOUNT.fullmatch(w) and ".." not in w.split("/") for w in pos[1:]):
            return text
    if head=="mdadm" and rest and rest[0]=="--detail" and all(_DEV.fullmatch(w) for w in rest[1:]):
        return text
    if head=="zpool" and rest and rest[0] in ("list","status","get") and all(_TOKEN.fullmatch(w) and ".." not in w for w in rest[1:]):
        return text
    if head=="zfs" and rest and rest[0] in ("list","get") and all(_TOKEN.fullmatch(w) and ".." not in w for w in rest[1:]):
        return text
    if words==["exportfs","-v"] or words==["showmount","-e","localhost"] or words==["iscsiadm","-m","session"] or words==["swapon","--show"]:
        return text
    if head in ("lvs","vgs","pvs"):
        pos = _take(words,{"--noheadings","-o","--options","--units","--separator","-a","--all"},{"-o","--options","--units","--separator"})
        if pos==[head] or pos and pos[0]==head and all(_TOKEN.fullmatch(w) for w in pos[1:]):
            return text
    raise ValueError("Only orders that show something")


def _host_look(platform,text):
    return {"docker":_docker,"git":_git,"helm":_helm,"tofu":_tofu,"storage":_storage}[platform](text)


def command(platform,text):
    """The order of a look, checked. Raises ValueError when it could change something."""
    if platform not in PLATFORMS or not isinstance(text,str) or not _LINE.fullmatch(text):
        raise ValueError("Invalid look")
    text,x = " ".join(text.split()) if REACH[platform]=="ssh" else text.strip(),PLATFORMS[platform]
    if x["reach"]=="sql":
        return _query(platform,text.rstrip("; "))
    if _BAD.search(text):
        raise ValueError("Orders that may change something are not allowed")
    if platform in _HOST_LOOK:
        return _host_look(platform,text)
    if x["reach"]=="tool":
        try:
            words = shlex.split(text)
        except ValueError:
            raise ValueError("Invalid look") from None
        flags = x["flags"]
        if platform=="aws" and words[:2]==["s3api","get-object-acl"]:
            # --key is specific to the metadata lookup. Never accept an output filename.
            flags = {"--bucket","--key","--query","--output","--region"}
            if _take(words[2:],flags,flags) or not {"--bucket","--key"} <= {w.split("=",1)[0] for w in words}:
                raise ValueError("Expected an object ACL lookup")
        if not x["look"].fullmatch(text) or any(w.startswith("-") and w.split("=")[0] not in flags for w in words):
            raise ValueError("Only orders that show something")
        if platform=="kubernetes":
            _kube(words)
        # The word that asks must not be the value of an option, and nothing is read from files.
        if any(_FILE.search(w) or w.startswith(("@","http:","https:")) for w in words):
            raise ValueError("Only orders that show something")
        return text
    if x["ping"] and x["ping"].fullmatch(text):
        return text
    if not x["look"].fullmatch(text):
        raise ValueError("Only orders that show something")
    # What is on the other side is not known: it may be a shell, where a pipe or a path would run a program.
    if platform=="network" and not re.fullmatch(r"[a-z]+(?: [\w.:,][\w.:,@/-]*)*",text,re.I):
        raise ValueError("Only orders that show something")
    if re.search(r"(?i)\|\s*find\s+[-/.~]|\|.*\s-(?:delete|exec\w*|ok\w*|fprint\w*|fls)\b",text):
        raise ValueError("Only orders that show something")
    if platform in ("mikrotik","network") and re.search(r"(?i)\b(?:file|show-sensitive|do|follow\S*|reboot|shutdown|reset\S*|remove|set|unset|add|disable|enable|import|run|upgrade|install|fetch|move|edit|flush|clear|format|save|load|send)\b",text):
        raise ValueError("Only orders that show something")
    if platform=="mikrotik":
        # RouterOS accepts shortened names and orders inside brackets: only known words, and conditions after «where».
        rest = re.split(r"\b(?:print|export)\b",text.casefold(),maxsplit=1)[1].split(" where ",1)[0].split()
        if re.search(r"[\[\]{}()]",text) or any(w not in _ROS_WORDS for w in rest):
            raise ValueError("Only orders that show something")
    if platform=="windows":
        # Asking for this class makes Windows check, and repair, everything installed.
        if "win32_product" in text.casefold():
            raise ValueError("Only orders that show something")
        if re.search(r"[|(){}\[\]\"'%&@\u2012-\u2015]",text):
            raise ValueError("One order, without pipes")
        if re.search(r"[\\/]{2}",text):  # a path of another computer
            raise ValueError("Only towards the practice network")
        # Only towards the practice network, not to look for what is open elsewhere.
        said = text.replace(":"," ").split()
        there = [said[i+1] if i+1<len(said) else "" for i,w in enumerate(said) if w.casefold() in ("-computername","-targetname","-server","-hostname")]
        if re.match(r"(?i)test-(?:net)?connection\b",text):
            there += [w for w in said[1:] if not w.startswith("-")]
        if any(not _NEAR.fullmatch(w) for w in there):
            raise ValueError("Only towards the practice network")
        # PowerShell accepts shortened parameters, and «-Name:value».
        if any(w.split(":")[0].casefold() not in _PARAMS for w in text.split()[1:] if w.startswith("-")):
            raise ValueError("Only orders that show something")
    if platform in ("vyos","checkpoint") and "|" in text:
        raise ValueError("One order, without pipes")
    return text


def _like(pattern,word):
    """Whether a LIKE pattern may take that word. One step per letter: what is written there never makes it slow."""
    open_ = {0}
    for c in pattern.casefold():
        open_ = set(range(min(open_),len(word)+1)) if c=="%" else {n+1 for n in open_ if n<len(word) and c in ("_",word[n])}
        if not open_:
            return False
    return len(word) in open_


def _inside(platform,text,plain):
    """Whether what is asked about the server itself is on its list."""
    text,low = " ".join(text.split())," ".join(plain.casefold().split())
    if platform=="postgresql":
        # Its name has to be written there, whole: one put together on the way could be any.
        asked = re.findall(r"(?i)\bcurrent_setting\"? ?\( ?'(\w+)' ?(?:, ?(?:true|false) ?)?\)",text)
        if len(asked)!=low.count("current_setting") or any(w.casefold() not in _PG_SETTINGS for w in asked):
            return False
        if m := re.fullmatch(r"(?i)show (.+)",text):
            return m[1].casefold() in _PG_SETTINGS
        if "pg_settings" in low:
            m = re.fullmatch(r"(?i)select [\w ,*]+ from (?:pg_catalog\.)?pg_settings where name ?(?:= ?('\w+')|in ?\( ?('\w+'(?: ?, ?'\w+')*) ?\))(?: order by \w+)?",text)
            return bool(m) and all(w.casefold() in _PG_SETTINGS for w in re.findall(r"\w+",m[1] or m[2]))
        return "pg_stat_wal_receiver" not in low
    if platform=="mysql":
        if re.match(r"show (?:(?:global|session) )?variables\b",low):
            m = re.fullmatch(r"(?i)show (?:(?:global|session) )?variables like '([\w%.]+)'",text)
            return bool(m) and not any(_like(m[1],w) for w in _MYSQL_SECRET)
        return not any(w in low for w in _MYSQL_SECRET)
    if platform=="mssql":
        return all(w in _MSSQL_SYS for w in re.findall(r"\bsys\s*\.\s*(\w*)",low)) and not re.search(r"\bsys(?:processes|servers|oledbusers|remotelogins|comments|cacheobjects|users|lockinfo)\b|\bmsdb\b",low)
    if platform=="oracle":
        views = re.findall(r"\b(?:dba|cdb)_(\w+)",low)
        # «user_id» may be a column of anybody: of these, only what is known is refused.
        more = re.search(r"\b(?:all|user)_(?:source|scheduler\w*|jobs|db_links|credentials|external\w*|\w*histograms|\w*col_statistics|sql\w*)\b",low)
        own = re.findall(r"\bg?v_?\$(\w+)",low)
        return not more and all(w in _ORACLE_VIEWS for w in views) and all(w in _ORACLE_V for w in own) and not re.search(r"\b(?!g?v_?\$)\w+\$|audit",low)
    return True


def _query(platform,text):
    """One query that reads. The database it is asked in goes through own_base(), in shell(), in devices and in the checks of a course:
    those where a server keeps its accounts are refused there, so a bare «user» is never that table."""
    if platform=="redis":
        if not _REDIS.fullmatch(text):
            raise ValueError("Only orders that show something")
        return text
    if platform=="mongodb":
        m = _MONGO.fullmatch(text)
        if not m or (m[1] in ("count","find","indexes"))!=bool(m[2]) or (m[3] and m[1] not in ("count","find")):
            raise ValueError("Only count, find, indexes, collections or version")
        if m[3]:
            _plain(json.loads(m[3]))
        return text
    if ";" in text or "\\" in text or not _SQL_START.match(text) or _SQL_WRITES.search(_strings(platform,text)) or \
            (platform=="mssql" and _MSSQL_WRITES.search(_strings(platform,text))) or not _known(_strings(platform,text)):
        raise ValueError("Only one query that reads")
    plain = _strings(platform,text)
    if _HIDDEN.search(plain) or platform=="mysql" and re.search(r"(?i)\bsys\s*\.",plain) or "conninfo" in text.casefold() or platform=="postgresql" and any(
            w not in _PG_CATALOGS and w not in _CALLS and not w.startswith(("pg_stat_","pg_statio_")) for w in re.findall(r"\bpg_\w+",plain.casefold())):
        raise ValueError("Only one query that reads")
    if any(w not in _INFORMATION for w in re.findall(r"\binformation_schema\s*\.\s*(\w*)",plain.casefold())):
        raise ValueError("Only one query that reads")
    if not _inside(platform,text,plain):
        raise ValueError("Only what a server says about itself without secrets")
    if platform=="mysql" and re.match(r"(?i)show\b",text) and not _MYSQL_SHOW.fullmatch(" ".join(text.split())):
        raise ValueError("Only one query that reads")
    return text


def _known(text):
    """Whether everything the query calls is in the list."""
    names = r"\(\s*[\w ]+(?:\s*,\s*[\w ]+)*\)"
    # The columns of «with x (a, b) as (select» and of «) as t (a, b)» look like a call and are not one.
    text = re.sub(rf"(?i)(\bwith(?:\s+recursive)?|,)\s+\w+\s*{names}(\s+as\s*(?:(?:not\s+)?materialized\s*)?\(\s*(?:select|with|values)\b)",r"\1 x\2",text)
    text = re.sub(rf"(?i)(\))\s*(?:as\s+)?(?!(?:and|or|not|in)\b)[^\W\d]\w*\s*{names}",r"\1 x",text)
    return all(m.casefold() in _CALLS for m in re.findall(r"([\w$@#]+)\s*\(",text))


def _kube(words):
    """Nothing from local files, and no values of secrets."""
    out = [w.split("=",1)[1] if w.startswith(("-o=","--output=")) else words[i+1] if w in ("-o","--output") and i+1<len(words) else None for i,w in enumerate(words)]
    out = [x for x in out if x is not None]
    if any(not _KUBE_OUT.fullmatch(x) for x in out):
        raise ValueError("Only orders that show something")
    kinds = [k.split("/")[0].casefold() for w in words[1:] if not w.startswith("-") for k in w.split(",")]
    named = any(k.split(".")[0] in ("secret","secrets") for k in kinds)
    # «describe» writes the token of a service account.
    if named and "describe" in words[:1]+[w for w in words[1:] if w=="describe"]:
        raise ValueError("Only orders that show something")
    if (named or any(k.split(".")[0]=="all" for k in kinds)) and any(x not in ("wide","name") for x in out):
        raise ValueError("Only orders that show something")


def _strings(platform,text):
    """The query without its texts, so that a word inside quotes is not taken for an order.

    Read from left to right, as the database does: a quote inside a quoted name does not open a text.
    Other ways to open a text are refused instead of read.
    What double quotes hold stays, because it may be the name of a function.
    """
    names = r'"[^"]*"'+{"mysql":r"|`[^`]*`","mssql":r"|\[(?:[^\]]|\]\])*\]"}.get(platform,"")
    out = re.sub(rf"'(?:[^']|'')*'|{names}",lambda m:"''" if m[0][0]=="'" else " "+m[0][1:-1].replace("'"," ")+" ",text)
    if out.count("'")%2 or '"' in out or re.search(r"(?i)(?<![a-z_])(?:n?q'|u&)",text) or \
            ("$" in text and platform=="postgresql"):  # $any tag$ opens a text there
        raise ValueError("Invalid query")
    return out


def _plain(value):
    """A filter of MongoDB, without the operators that run code."""
    if isinstance(value,dict):
        for k,v in value.items():
            if k in ("$where","$function","$accumulator","$expr","$regex","$text"):
                raise ValueError("Operator not allowed")
            _plain(v)
    elif isinstance(value,list):
        for v in value:
            _plain(v)


def mongo(text):
    """(action, collection, filter) of an order already checked."""
    m = _MONGO.fullmatch(text)
    return m[1],m[2] or "",json.loads(m[3]) if m[3] else {}


# ---- what the answer says ----
REJECTED = re.compile(
    r"(?im)^\s*(?:%\s?(?:invalid|incomplete|ambiguous|unknown|authorization|bad)"
    r"|\^?\s*(?:incomplete command\b|syntax error|unknown command|unknown action|bad command name|expected end of command"
    r"|error: unrecognized|invalid (?:command|input|syntax)|command (?:parse error|fail)"
    r"|not enough permissions\b|parsing error|unrecognized command|wrong parameter|% ?invalid)"
    r"|.*\bcommand parse error\b|.*Command fail\. Return code"
    r"|cat: /(?:etc/version|usr/local/opnsense/version/core): No such file or directory"
    # PowerShell, Redis and the shells behind some equipment.
    r"|\+\s*(?:CategoryInfo|FullyQualifiedErrorId)\s*:"
    r"|.*\b(?:access is denied|acceso denegado|command not found|permission denied)\b|.*is not recognized as\b"
    r"|\(?(?:error\) )?(?:NOAUTH|NOPERM|WRONGPASS)\b)"
)
WANTS = ("text","absent","line")


# In these, «V1» and «v1» are two names. Equipment writes the same word in either way.
CASED = ("git",)


def flat(text,on=""):
    text = re.sub(r"[ \t]+"," ",text)
    return text if on in CASED else text.casefold()


def judge(check,output):
    """("0" met, "1" not met or "3" not proven, what was seen). It never repeats what the equipment said."""
    if output is None:
        return "3","no-answer"
    if REJECTED.search(output):
        return "3","rejected"
    on = check.get("on","")
    text = flat(output,on)
    if "text" in check and flat(check["text"],on) not in text:
        return "1","not-there"
    if "absent" in check and flat(check["absent"],on) in text:
        return "1","still-there"
    if "line" in check and not any(_in_order(check["line"],row,on) for row in text.splitlines()):
        return "1","not-there"
    return ("0","") if any(k in check for k in WANTS) else ("3","manual")


def _in_order(words,row,on=""):
    at = 0
    for w in words:
        m = re.search(r"(?<![\w.])"+re.escape(flat(w,on))+(r"(?!\w|\.\d)" if w[-1:].isdigit() else r"(?!\w)"),row[at:])
        if not m:
            return False
        at += m.end()
    return True


_NUMBER = re.compile(r"-?\d{1,15}(?:\.\d{1,15})?")
_ADDS = {"count","sum","avg","min","max","round","coalesce"}


_COUNTED = re.compile(r"(?is)\s*select\s+(?:count\(\s*(?:\*|(?:distinct\s+)?[\w.]+)\s*\)(?:\s+as\s+\w+)?\s+from\s+[\w.]+"
                      r"|(?:[\w.]+|(?:sum|avg|min|max)\(\s*[\w.]+\s*\)|round\(\s*(?:sum|avg|min|max)\(\s*[\w.]+\s*\)\s*(?:,\s*\d\s*)?\))(?:\s+as\s+\w+)?\s+from\s+study_lab\.\w+)(?![\w.(])(.*)")


def shown(sql):
    """Whether a wrong number can be told: how many there are, or what a column of the practice tables says.

    Only in the simplest queries, those that can be read whole. In any other, the number may come from the letters of a private text.
    """
    m = _COUNTED.fullmatch(re.sub(r"'(?:[^']|'')*'","''",sql))
    # One table only, except to count: with another one beside it, the column could be of that other.
    alone = m and (re.match(r"(?i)\s*select\s+count\(",sql) or not re.search(r"(?i),|\bjoin\b",re.sub(r"\([^()]*\)","",m[1])))
    return bool(alone) and not re.search(r"(?i)[\"`\[\\{$]|::|--|/\*|\b(?:select|union|intersect|except|minus|table|values)\b",m[1]) and all(
        w.casefold() in _ADDS|{"in","and","or","not","where","on","having","by"} for w in re.findall(r"([^\s(]*)\s*\(",m[1]) if w)


def compare(check,rows):
    """The same for a query. rows: lists of texts, or None when there was no answer."""
    if rows is None:
        return "3","no-answer"
    if "rows" in check and len(rows)!=check["rows"]:
        return "1",f"{len(rows)} rows"
    if "value" in check:
        if not rows or not rows[0]:
            return "1","nothing"
        seen = rows[0][0]
        if not same(seen,check["value"]):
            # A number helps to find the mistake. Any other text may be private.
            return "1",seen if _NUMBER.fullmatch(seen) and shown(check["sql"]) else "other-value" if seen else "nothing"
    if "text" in check and not any(flat(check["text"]) in flat(" ".join(row)) for row in rows):
        return "1","not-there"
    return ("0","") if any(k in check for k in ("rows","value","text")) else ("3","manual")


def same(seen,want):
    """12, 12.0 and 12.00 are the same number. Everything else is compared as it is."""
    if seen.strip()==want.strip():
        return True
    try:
        a,b = Decimal(seen.strip()),Decimal(want.strip())
        return a.is_finite() and a==b
    except InvalidOperation:
        return False


# ---- on a connected Linux machine ----
# The database is asked as its own administrator. If that is not possible, nothing was proven.
SHELL = r'''PATH=$PATH:/usr/local/bin:/usr/sbin
as() { u=$1; shift; if [ "$(id -un)" = "$u" ]; then "$@"; elif [ "$(id -u)" = 0 ]; then runuser -u "$u" -- "$@"; else sudo -n -u "$u" -- "$@"; fi; }
ask_postgresql() { (cd /; as postgres env PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=15000' timeout 20 psql -X -q -At -F "	" -v ON_ERROR_STOP=1 -d "${2:-postgres}" -c "$1"); }
ask_mysql() { c=$(command -v mariadb || command -v mysql) || return 9; as root timeout 20 "$c" -N -B --init-command='SET SESSION TRANSACTION READ ONLY' ${2:+-D "$2"} -e "$1"; }
ask_redis() { c=$(command -v redis-cli || command -v valkey-cli) || return 9; printf '%s\n' "$1" | timeout 20 "$c" -n "${2:-0}"; }
ask_mongodb() { timeout 30 docker exec mongodb sh -c 'exec mongosh --quiet ${MONGO_INITDB_ROOT_USERNAME:+-u "$MONGO_INITDB_ROOT_USERNAME" -p "$MONGO_INITDB_ROOT_PASSWORD"} --eval "$1"' _ "$1"; }
ask_frr() { if command -v vtysh >/dev/null; then as root timeout 20 vtysh -c "$1"; else timeout 20 docker exec frr vtysh -c "$1"; fi; }'''
DETECT = r'''[ "$(ask_postgresql 'select 1' 2>/dev/null)" = 1 ] && echo "@@M cap postgresql"
[ "$(ask_mysql 'select 1' 2>/dev/null)" = 1 ] && echo "@@M cap mysql"
[ "$(ask_redis PING 2>/dev/null)" = PONG ] && echo "@@M cap redis"
command -v docker >/dev/null && ask_mongodb 1 >/dev/null 2>&1 && echo "@@M cap mongodb"
{ command -v vtysh || [ "$(docker inspect -f '{{.State.Running}}' frr 2>/dev/null)" = true ]; } >/dev/null 2>&1 && ask_frr 'show version' >/dev/null 2>&1 && echo "@@M cap frr"
command -v aws >/dev/null && [ -s ~/.aws/credentials ] && echo "@@M cap aws"
command -v az >/dev/null && [ -s ~/.azure/azureProfile.json ] && echo "@@M cap azure"
command -v gcloud >/dev/null && [ -s ~/.config/gcloud/credentials.db ] && echo "@@M cap gcloud"
command -v git >/dev/null && echo "@@M cap git"
command -v helm >/dev/null && echo "@@M cap helm"
command -v tofu >/dev/null && echo "@@M cap tofu"
command -v lsblk >/dev/null && echo "@@M cap storage"
command -v python3 >/dev/null && echo "@@M cap python"
command -v node >/dev/null && echo "@@M cap node"
command -v go >/dev/null && echo "@@M cap go"
command -v gcc >/dev/null && echo "@@M cap c"
command -v javac >/dev/null && echo "@@M cap java"
command -v julia >/dev/null && echo "@@M cap julia"
'''
_BIN = {"kubernetes":"kubectl","aws":"aws --no-cli-pager","azure":"az","gcloud":"gcloud"}


def _js(text,database):
    action,name,where = mongo(text)
    target = f"db.getSiblingDB({json.dumps(database or 'test')})"
    rows = {"count":f"[[c.countDocuments({json.dumps(where)})]]","find":f"c.find({json.dumps(where)}).limit(50).toArray().map(x=>[JSON.stringify(x)])",
            "indexes":"c.getIndexes().map(x=>[x.name,JSON.stringify(x.key),x.unique?'unique':''])","collections":f"{target}.getCollectionNames().map(x=>[x])","version":"[[db.version()]]"}[action]
    return f"const c={target}.getCollection({json.dumps(name or 'x')});for(const r of {rows})print(r.join('\\t'))"


def _folder(directory):
    """A relative exercise folder. git and tofu never follow an absolute path or .."""
    if not isinstance(directory,str) or not re.fullmatch(r"[\w.+-][\w.+/-]{0,120}",directory) or directory.startswith("/") or ".." in directory.split("/"):
        raise ValueError("Invalid folder")
    return directory


def own_base(platform,database):
    """The databases where the server keeps its accounts are not asked, not even by a name without its prefix."""
    if str(database or "").casefold() in {"mysql":("mysql","sys","performance_schema","information_schema"),"mongodb":("admin","config","local")}.get(platform,()):
        raise ValueError("Invalid database")


# What Docker describes, field by field: its variables, options, labels and orders may hold passwords, and they are never asked for.
# The names are those of its program, not those of its JSON. Written together, both would not work.
def _shape(**fields):
    return "{"+",".join(f'"{k}":'+(v if v[:1] in "{[" else "{{json ."+v+"}}") for k,v in fields.items())+"}"


def _same(base,names):
    return _shape(**{n:base+n for n in names.split()})


_NETS = ('{{$c := ""}}{{range $k, $v := .NetworkSettings.Networks}}{{$c}}{{json $k}}:{"IPAddress":{{json $v.IPAddress}},"Gateway":{{json $v.Gateway}},'
         '"MacAddress":{{json $v.MacAddress}},"NetworkID":{{json $v.NetworkID}},"Aliases":{{json $v.Aliases}}}{{$c = ","}}{{end}}')
_DESCRIBES = {
    "container":_shape(Id="ID",Name="Name",Created="Created",Image="Image",RestartCount="RestartCount",
                       State=_same("State.","Status Running Paused Restarting OOMKilled Dead ExitCode StartedAt FinishedAt")[:-1]+',"Health":{"Status":{{if .State.Health}}{{json .State.Health.Status}}{{else}}null{{end}}}}',
                       Config=_same("Config.","Image User WorkingDir Hostname ExposedPorts"),
                       HostConfig=_same("HostConfig.","NetworkMode RestartPolicy Memory ReadonlyRootfs Privileged PortBindings CapAdd CapDrop AutoRemove"),
                       Mounts="Mounts",NetworkSettings='{"Ports":{{json .NetworkSettings.Ports}},"Networks":{ '+_NETS+"}}"),
    "image":_shape(Id="ID",RepoTags="RepoTags",RepoDigests="RepoDigests",Created="Created",Size="Size",Architecture="Architecture",Os="Os",
                   Config='{ {{if .Config}}"User":{{json .Config.User}},"WorkingDir":{{json .Config.WorkingDir}},"ExposedPorts":{{json .Config.ExposedPorts}}{{end}}}'),
    "network":_shape(Name="Name",Id="ID",Created="Created",Scope="Scope",Driver="Driver",Internal="Internal",Attachable="Attachable",
                     IPAM='{"Driver":{{json .IPAM.Driver}},"Config":{{json .IPAM.Config}}}',Containers="Containers"),
    "volume":_same("","Name Driver Mountpoint Scope CreatedAt"),
}


def _describe(words):
    """Each name is looked for as Docker does: a container, an image, a network, a volume."""
    kind = {"network":["network"],"volume":["volume"]}.get(words[0]) or [w.split("=",1)[1] if "=" in w else words[n+1] for n,w in enumerate(words) if w.split("=",1)[0]=="--type"][-1:] or list(_DESCRIBES)
    names,skip = [],False
    for w in words[words.index("inspect")+1:]:
        if not skip and not w.startswith("-"):
            names.append(w)
        skip = w=="--type"
    return " && ".join("{ "+" || ".join(f"seen=$(timeout 20 docker {k} inspect -f {shlex.quote(_DESCRIBES[k])} -- {shlex.quote(n)})" for k in kind)+"; }"
                       # A space after each name, as Docker writes it when nothing is asked of it.
                       +r""" && printf '%s\n' "$seen" | sed 's/":\([^ ]\)/": \1/g'""" for n in names)


def shell(platform,text,database="",directory=""):
    """Shell that writes the answer of one look, already checked, to its output."""
    q = shlex.quote
    # psql would take «host=…» or «options=…» here.
    if database and not re.fullmatch(r"\d{1,4}" if platform=="redis" else r"[A-Za-z_][\w$-]{0,62}",database):
        raise ValueError("Invalid database")
    own_base(platform,database)
    if platform=="mongodb":
        return f"ask_mongodb {q(_js(text,database))}"
    if platform in LOCAL:
        return f"ask_{platform} {q(text)} {q(database)}"
    if platform=="frr":
        return f"ask_frr {q(text)}"
    if platform in _HOST_LOOK:
        words = shlex.split(text)
        if platform=="git":
            # Flags we add ourselves. The course cannot pass -c: a repo config must not run a helper.
            # An empty fsmonitor value disables the hook. A command name there would run it.
            if words and words[0] in ("log","show","diff"):
                words = [words[0],"--no-ext-diff","--no-textconv",*words[1:]]
            # Hooks and signature programs of the repo do not run either, and a look does not touch the index.
            words = ["git","--no-optional-locks","-c","core.hooksPath=/dev/null",*(x for k in ("gpg","gpg.ssh","gpg.x509") for x in ("-c",k+".program=false")),"-c","core.fsmonitor=","-c","core.pager=cat","-c","diff.external=",*words]
        elif platform=="docker":
            words = ["docker",*words]
        elif platform=="helm":
            words = ["helm",*words]
        elif platform=="tofu":
            words = ["tofu",*words]
        body = "timeout 20 "+" ".join(map(q,words))
        name = next((w for w in words[2:] if not w.startswith("-")),"") if words[:2]==["tofu","output"] else ""
        if name:
            # Asked by its name, OpenTofu writes even a sensitive value. The list says which ones are.
            # Without that list, or if the name is not in it, nothing is asked.
            body = f"all=$(timeout 20 tofu output -no-color 2>/dev/null) && printf '%s\\n' \"$all\" | grep -q {q('^'+name+' = ')} && ! printf '%s\\n' \"$all\" | grep -Fqx -- {q(name+' = <sensitive>')} && {body}"
        if platform=="docker" and "inspect" in words[1:3] and not any(w.split("=",1)[0] in ("-f","--format") for w in words):
            body = _describe(words[1:])
        if platform=="docker" and "top" in words[1:2]:
            body += " -eo pid,user,comm"
        if platform=="docker" and "ps" in words[1:2] and not any(w.split("=",1)[0] in ("--format","-q","--quiet") for w in words):
            body += " --format "+q("table {{.ID}}\\t{{.Image}}\\t{{.CreatedAt}}\\t{{.Status}}\\t{{.Ports}}\\t{{.Names}}")
        if platform=="helm" and "status" in words:
            # Its notes are free text, and some charts write there how to enter.
            body = f"seen=$({body}) && printf '%s\\n' \"$seen\" | sed '/^NOTES:/,$d'"
        if platform=="git" and "remote" in words:
            # An address may carry its user and password.
            body = f"seen=$({body}) && printf '%s\\n' \"$seen\" | sed 's#://[^/[:space:]]*@#://#g'"
        if directory:
            # A link would take it out of the folder of the exercises.
            body = f'(_in=$(pwd -P) && cd -- {q(_folder(directory))} && case "$(pwd -P)/" in "$_in"/*) ;; *) false;; esac && {body})'
        return body
    return "timeout 25 "+_BIN[platform]+" "+" ".join(map(q,shlex.split(text)))


# ---- the starting point of an exercise with data ----
TYPES = {"int":("integer","int"),"text":("text","varchar(255)"),"number":("numeric(12,2)","decimal(12,2)"),"date":("date","date"),"bool":("boolean","boolean")}
SPACE = "study_lab"  # the only place where a preparation writes in a database
WORK,PAST = "study_new_","study_old_"


_IDENT = re.compile(r"[a-z][a-z0-9_]{0,40}")


def clear(platform,name):
    """The order that takes the table away. What the learner hung from it, like a view, goes too when it is in the same space.

    Anything of another space that depends on it stops the order, and nothing is lost.
    """
    if platform=="mysql":
        return f"drop table if exists {SPACE}.{name}"
    place = f"to_regclass('{SPACE}.{name}')"
    return ("do $$ declare v record; begin "
            f"for v in with recursive d(o,n) as (select {place}::oid,0 union select r.ev_class,d.n+1 from d join pg_depend p on p.refclassid='pg_class'::regclass and p.refobjid=d.o and p.classid='pg_rewrite'::regclass "
            "join pg_rewrite r on r.oid=p.objid where r.ev_class<>d.o and d.n<20) "
            f"select c.relname t,c.relkind k from d join pg_class c on c.oid=d.o join pg_namespace s on s.oid=c.relnamespace where s.nspname='{SPACE}' and d.n>0 and c.relkind in ('v','m') group by c.relname,c.relkind order by max(d.n) desc "
            f"loop execute 'drop '||case v.k when 'm' then 'materialized view' else 'view' end||' {SPACE}.'||quote_ident(v.t); end loop; "
            f"for v in select n.conname t,r.relname k from pg_constraint n join pg_class r on r.oid=n.conrelid join pg_namespace s on s.oid=r.relnamespace where n.contype='f' and n.confrelid={place} and n.conrelid<>n.confrelid and s.nspname='{SPACE}' "
            f"loop execute 'alter table {SPACE}.'||quote_ident(v.k)||' drop constraint '||quote_ident(v.t); end loop; "
            f"drop table if exists {SPACE}.{name}; end $$")


def pointed(name):
    """For MySQL: it ends in an error, which stops all that comes after, when a foreign key of another table points to this one."""
    return ("select if((select count(*) from information_schema.key_column_usage where "
            f"referenced_table_schema='{SPACE}' and referenced_table_name='{name}' and not (table_schema='{SPACE}' and table_name='{name}'))>0,"
            "(select table_name from information_schema.tables),'')")


def table(platform,name,columns,rows):
    """Orders that leave one small table as the exercise needs it, in a space of its own."""
    if platform not in ("postgresql","mysql") or not isinstance(name,str) or not _IDENT.fullmatch(name) or name.startswith((WORK,PAST)):
        raise ValueError("Invalid table")
    if not isinstance(columns,list) or not 1<=len(columns)<=12 or not isinstance(rows,list) or len(rows)>30:
        raise ValueError("Invalid table")
    clean = []
    for col in columns:
        if not isinstance(col,(list,tuple)) or len(col)!=2 or not isinstance(col[0],str) or not _IDENT.fullmatch(col[0]) or col[1] not in TYPES:
            raise ValueError("Invalid table")
        clean.append((col[0],col[1]))
    if len({c for c,_ in clean})!=len(clean):
        raise ValueError("Invalid table")
    kind = 0 if platform=="postgresql" else 1
    def cell(value,ctype):
        if isinstance(value,str) and (len(value)>80 or re.search(r"[\x00-\x1f\x7f\\;]",value)):
            raise ValueError("Invalid table")
        if ctype=="int" and type(value) is int and -2**31<=value<2**31:
            return str(value)
        if ctype=="number" and type(value) in (int,float) and abs(value)<10**9:
            return str(value)
        if ctype=="bool" and type(value) is bool:
            return "true" if value else "false"
        if ctype=="date" and isinstance(value,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
            try:
                datetime.date.fromisoformat(value)
            except ValueError:
                raise ValueError("Invalid table") from None
            return "'"+value+"'"
        if ctype=="text" and isinstance(value,str):
            return "'"+value.replace("'","''")+"'"
        raise ValueError("Invalid table")
    body = []
    for row in rows:
        if not isinstance(row,(list,tuple)) or len(row)!=len(clean):
            raise ValueError("Invalid table")
        body.append("("+", ".join(cell(v,t) for v,(_,t) in zip(row,clean))+")")
    # MySQL cannot undo a drop: there the new one is made apart, and takes the name when it is whole.
    made = WORK+name if platform=="mysql" else name
    out = [f"create {'schema' if platform=='postgresql' else 'database'} if not exists {SPACE}",clear(platform,made),
           f"create table {SPACE}.{made} ("+", ".join(f"{c} {TYPES[t][kind]}" for c,t in clean)+")"]
    if body:
        out.append(f"insert into {SPACE}.{made} values "+", ".join(body))
    if made!=name:
        # Both change names at once, so there is always one. And nothing starts if another table points to it.
        out.insert(0,pointed(name))
        past = PAST+name
        out += [clear(platform,past),f"create table if not exists {SPACE}.{name} like {SPACE}.{made}",
                f"rename table {SPACE}.{name} to {SPACE}.{past}, {SPACE}.{made} to {SPACE}.{name}",clear(platform,past)]
    return out


def shell_table(platform,orders):
    text = shlex.quote(";\n".join(orders)+";")
    if platform=="postgresql":
        return f"(cd /; printf %s {text} | as postgres timeout 60 psql -X -q -1 -v ON_ERROR_STOP=1 -d postgres -f - >/dev/null)"
    return f"printf %s {text} | as root timeout 60 \"$(command -v mariadb || command -v mysql)\" >/dev/null"


def catalogue():
    """What the page offers to connect, and the names of everything."""
    return {"groups":GROUPS,"platforms":[dict(id=k,name=x["name"],group=x["group"],reach=x["reach"],port=x.get("port",0),user=x.get("user",""),auth=x.get("auth",""),note=x.get("note",""),full=k in FULL,free=x.get("free","")) for k,x in PLATFORMS.items()]}
