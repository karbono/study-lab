# OSPF neighbors with FRRouting

OSPF picks a neighbor and, once the link-state databases match, the state becomes Full. If it stays in Init, the hello only gets through one way. 2-Way can be normal: on a network with several routers, those that are neither DR nor BDR stay there with each other. It is a problem when the neighbor that should reach Full goes no further.

## Example

Check the state of each neighbor of the process.

```
R1#show ip ospf neighbor
```

# BGP summary with FRRouting

The BGP summary fits on one screen: it identifies the router, lists the neighbors and says how many prefixes each one sent. It shows whether a session is established without dumping the whole table.

## Example

Ask the router for the BGP session summary.

```
R1#show ip bgp summary
BGP router identifier 192.0.2.1, local AS number 65001
```

# Routes stored in PostgreSQL

The practice keeps routes in the study_lab space, never in the public schema. Each row has a destination, a next hop and a boolean that says whether that route is in use.

## Example

Read the destination of the routes that are still active.

```
postgres=# select destino from study_lab.rutas where activa
```

# Network notices in PostgreSQL

Notices carry an integer level. Level 1 is practice noise. What has to be counted is everything above that.

## Example

Count the notices whose level is above one.

```
postgres=# select count(*) from study_lab.avisos where nivel > 1
```

# FortiGate status

System status reports the version and the serial number without changing any policy. A read-only account is enough.

## Example

Ask the firewall for its system status.

```
FGT #get system status
```

# VLANs on a Cisco switch

The VLAN summary lists the number, the name and whether it is active. The default VLAN is the first line of a lab switch that still has it.

## Example

Look at the VLAN summary of the switch.

```
SW1#show vlan brief
```
