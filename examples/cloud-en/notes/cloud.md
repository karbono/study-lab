# A local cloud with Moto

AWS is a set of APIs. Creating a user, a network or a bucket is a signed HTTP request, not a click with hidden effects. On a paid account that request reaches Amazon's sites and can cost money. In this course it never leaves the machine. Moto is a service that speaks the same protocol and answers like AWS, but it keeps resources in memory. If the process stops, what you created disappears. In a lab that is an advantage: you can break the exercise and start again without invoices or forgotten resources.

Study Lab installs the AWS CLI and starts Moto listening only on 127.0.0.1, port 5000. The CLI reads two files in your home directory, config and credentials. The installer sets the region to us-east-1 and the local address of the service. After that a normal aws command already talks to Moto. You do not repeat the address on every command. If those files already existed and were not the lab pair, the installer stops and leaves them alone. A real account configuration must not be mixed with these exercises.

The first useful question is not to create anything. It is to know which identity you are using. sts get-caller-identity returns the account, the ARN and an identifier. On Moto the practice account is 123456789012. The ARN says whether you act as an IAM user or as a role. If a machine also holds work credentials and that command shows an account that is not the practice one, stop and check the configuration: the local endpoint is not active and you would be asking real AWS.

The CLI can paginate and colour its output. When the app checks, it adds --no-cli-pager so the output fits and does not wait for a key. You can ask for --output text or json. text is easy to read. json is what --query walks. A query is a path inside the document, for example Account. Run the command without a query first, look at the field names and keep one. Do not copy a query from another service: the keys do not match.

Typical mistakes. Copying a key from a paid account just to try: you do not need it, and the lab already has its own identity. Changing region in the middle of an exercise: a resource created in us-east-1 does not show up if you ask in another region, and Moto treats each region as a separate drawer. Treating a connection failure as an internet failure: if the CLI cannot connect, Moto is stopped. And pasting, against a real account, documentation examples that create a NAT or a load balancer: here those commands stay on port 5000.

Every solution in this course starts by defining an aws function that adds the local endpoint. A paste then cannot talk to a paid account even if the CLI had another configuration. The practice account is still 123456789012. If that function is not there, do not run the rest.

How to check. The app runs the read-only command and looks for account 123456789012. You do not create anything. If the output is empty, install AWS from the machines page and ask for the identity again.

## Example: identity

Ask only for the account number.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws sts get-caller-identity --query Account --output text
```

# IAM users

IAM is the identity service of the account. An IAM user is not a Linux user. It has no home directory, no shell and no entry in /etc/passwd. It is a name inside the account that you can hand keys to, or that you can allow to assume a role. It separates people and programs: each one leaves a trail under its own ARN. Sharing a single user across a whole team erases that trail and forces everyone to rotate a key when one person leaves.

In this lab the user is called study-ada. The name is deliberately dull and stable, so a check can look for it. create-user registers it. get-user reads it. There is no web console to click: Moto does not have one, and the CLI is the same tool you would use later against a real account. Creation does not grant permissions. A new user cannot create networks or buckets until a policy allows it. That is the sound order: the identity exists first, then you decide what it may do.

The name allows letters, digits and a few signs. Avoid spaces and casual capitals. AWS treats names as case-sensitive in several places, and a query that looks for study-ada will not find Study-Ada. Do not use the account root user for daily work either. Root exists for a handful of billing and recovery tasks. Everything else is done with users or roles of limited permission. Root is not even in play here: Moto answers with the practice identity.

Typical mistakes. Creating the user in another region out of habit: IAM is global to the account, but other commands in this course are not, so leave the CLI in us-east-1. Deleting and recreating the user to rename it: attached policies do not travel with the new name and you are left with an empty user. Saving an access key in a repository file: this course does not need you to generate keys. And assuming the user can already administer the account because get-user answers: an answer only proves that the user exists.

How to check. The app calls get-user for the name study-ada and looks for that name in the output. If it says the user does not exist, the create did not reach Moto or you talked to another endpoint.

## Example: create

Create the user and read it back.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws iam create-user --user-name study-ada
aws iam get-user --user-name study-ada --query User.UserName --output text
```

# IAM groups

A group collects users who should be allowed the same things. You change the group once and it affects whoever is inside. It is not a Linux group and it does not appear in getent. It is another IAM list. One person can be in several groups: one for general reading and another for the team that administers a particular bucket. The effective permission is the sum of what their policies allow, cut by any explicit deny.

The practice group is called study-readers. study-ada has to be inside it. If you start with this exercise and the user does not exist, create the user first: add-user-to-group does not invent users. get-group returns the group and the member list. That list is the evidence, not the fact that an empty group exists. A group with nobody in it changes nothing on the day someone tries to work.

get-group shows the members at the time you ask. If you add someone later, you have to read again: the previous output does not update itself. On Moto the list is small and fits on one screen. On a real account a group can hold hundreds of people and the CLI paginates. That is why the check asks for a query of the names and not a whole screenshot that gets cut off. If the name study-ada is not in that list, it is not in the group, even if you remember running the command.

Name the group after the job, not after the person. study-readers still makes sense when another colleague joins. ada-group stops making sense. Do not put someone who only reads in the same group as someone who can wipe the account. Separating those two roles is easier on the day you create the group than six months later, when nobody remembers why a permission was granted.

Typical mistakes. Attaching policies to the user and leaving the group empty, so the group is decoration. Writing the group name in the query and not checking the members. Creating the group in one account and the user in another: there is only one account here, the Moto one, but the habit is expensive outside. And deleting the group to rebuild it without looking at who was inside: membership does not restore itself.

How to check. The app reads the group study-readers and looks for the name study-ada among the users. Both have to show up together.

## Example: member

Create the group, add study-ada and check the list.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws iam create-user --user-name study-ada
aws iam create-group --group-name study-readers
aws iam add-user-to-group --user-name study-ada --group-name study-readers
aws iam get-group --group-name study-readers --query Users[].UserName --output text
```

# Read-only policies

A policy is a document that allows or denies actions. AWS ships managed policies, written by them, and policies you write yourself. ReadOnlyAccess is a managed one: it lets you look at almost every service and does not let you create, delete or modify. It is a reasonable permission for someone who will inspect the account and not operate it. AdministratorAccess does the opposite and has no place in a reading exercise.

Attaching is different from writing. attach-user-policy joins a policy that already exists, identified by its ARN, to a user. The ARN of ReadOnlyAccess ends in policy/ReadOnlyAccess and starts with arn:aws:iam::aws, with aws in the account position: it is an AWS policy, not a policy of account 123456789012. list-attached-user-policies shows what got attached. The name you should see is ReadOnlyAccess, not the whole ARN.

The Moto container starts with the managed policies loaded. Without that, ReadOnlyAccess does not exist and attach-user-policy says it is missing. If that happens, install AWS again from the machines page: the installer recreates the container with that option. Do not invent another policy with the same name.

ReadOnlyAccess is not a substitute for judgement. Whoever holds it can read configurations, instance lists and, if a bucket is readable by the account, its objects too. In the lab the data is fictional. On a work account, attaching that policy to many people is still a wide read. Use it for people who operate and diagnose, not as the default permission of a whole company. When the job is a single bucket, a short policy that names that ARN is better than the managed one.

An inline policy lives inside the user and is not reused. You do not need one here. You also do not need a document with a wildcard action and a wildcard resource: that is administrator access hidden in a short sentence. If you later write your own policy, limit it to the actions and ARNs the job needs, and give it a Sid that explains the intent. A Sid is a label inside the JSON, useful when you read the document six months later.

Typical mistakes. Attaching the policy to the group and checking the user, or the reverse: the app looks at the user study-ada. Copying an ARN from another region or another partition. Believing that ReadOnlyAccess stops you reading sensitive data: it allows a lot of reading, including buckets if someone opened them. And generating an access key for the user just to try the permission: the check uses the identity the CLI already has.

How to check. The app lists the policies attached to study-ada and looks for ReadOnlyAccess. If the user does not exist, create it in the same solution.

## Example: attach

Attach the managed policy and list the result.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws iam create-user --user-name study-ada
aws iam attach-user-policy --user-name study-ada --policy-arn arn:aws:iam::aws:policy/ReadOnlyAccess
aws iam list-attached-user-policies --user-name study-ada --query AttachedPolicies[].PolicyName --output text
```

# A network of your own

A VPC is the account's network. You choose a CIDR range and, later, subnets inside it. The range 10.50.0.0/16 means addresses start with 10.50 and sixteen bits are the prefix: the other sixteen are hosts. That is about sixty-five thousand addresses, not a single machine. 10.50.0.0/16 is not an address you can assign to a server. It is the continent they will live in.

Moto already has a default VPC. It lets other exercises start, and it is not yours. Yours is recognised by the name study-net and by the range 10.50.0.0/16. The name is not a fixed field of the resource: it is a tag, the Name tag. create-vpc returns an identifier that starts with vpc-. create-tags writes the tag onto that identifier. Without a tag, describe-vpcs shows you several networks and you cannot tell which one is the exercise.

This exercise does not require subnets inside the VPC yet. You do not need them for the check to pass. A subnet would be a smaller slice, for example 10.50.1.0/24, where interfaces would live later. Creating one now does not hurt, but it does not replace the tag or the VPC range.

The ranges 10.0.0.0/8, 172.16.0.0/12 and 192.168.0.0/16 are private. Do not announce them to the internet and do not pick a slice you already use on your home network if you ever connect the two with a VPN: the routes collide. Moto has no VPN, but the habit matters. Two VPCs may use the same range if they never talk. The moment you connect them, the overlap is a design fault, not a detail.

Typical mistakes. Filtering by the vpc- identifier you saw yesterday: when Moto restarts the identifier changes. Filtering by the range without the tag, and accepting the default VPC if it happens to match. Choosing a /32 because it sounds like a large network: a /32 is a single host. And creating the VPC in another region: the app's filter asks in the CLI's default region.

How to check. The app looks for a VPC tagged Name=study-net and checks that its range is 10.50.0.0/16. Both conditions go together.

## Example: network

Create the VPC and give it the name.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
id=$(aws ec2 create-vpc --cidr-block 10.50.0.0/16 --query Vpc.VpcId --output text)
aws ec2 create-tags --resources "$id" --tags Key=Name,Value=study-net
aws ec2 describe-vpcs --filters Name=tag:Name,Values=study-net --query Vpcs[].CidrBlock --output text
```

# Instances and security groups

An instance is a virtual machine. On real AWS, run-instances reserves capacity and boots a system. On Moto the command is recorded and describe-instances returns it, but there is no kernel and no disk. That is enough to learn the model: the instance has a type, an image and one or more security groups. The type t3.micro is a size, not a performance promise in this lab. The image ami-study-lab is an invented identifier: Moto accepts it and downloads nothing.

A security group is a stateful firewall in front of the interface. Inbound traffic that is not allowed is dropped. Outbound traffic is usually allowed, and the reply to an allowed connection comes back without an extra rule. The group study-web must accept TCP 443 only from 10.50.1.0/24. That range is an example subnet, 256 IPv4 addresses, not the whole internet. 0.0.0.0/0 means any source. Do not use it here.

Port 443 is HTTPS. Opening it does not create a web server: it only lets traffic reach the instance. If nothing is listening inside, the connection fails anyway. The exercise checks the rule and the instance, not a page. Moto does not really open the port on your Linux machine either. The rule exists in the local AWS model, which is what describe-security-groups shows.

The group is created in the default VPC if you do not name another. The instance is launched by citing the group name. It is then tagged Name=study-web so you can find it without saving the i- identifier. Order matters: the group and the rule first, then the instance that uses them. Authorising a port on a group the instance does not have opens nothing.

Typical mistakes. Opening 22 to any source so you can look around. Opening every port because the service is not decided yet. Confusing the security group with a firewall list inside the operating system: the instance may have one too, and both have to allow the flow. And checking the default group of the VPC, which is not called study-web.

How to check. The app looks for an instance tagged study-web of type t3.micro that uses the group study-web. That group opens 443 from 10.50.1.0/24 and not from 0.0.0.0/0.

## Example: instance

Create the group, open only 443 and launch the instance.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws ec2 create-security-group --group-name study-web --description study-web
aws ec2 authorize-security-group-ingress --group-name study-web --protocol tcp --port 443 --cidr 10.50.1.0/24
id=$(aws ec2 run-instances --image-id ami-study-lab --instance-type t3.micro --security-groups study-web --query 'Instances[0].InstanceId' --output text)
aws ec2 create-tags --resources "$id" --tags Key=Name,Value=study-web
```

# A port closed to the world

Somebody left a note in the exercise folder asking for administrative access, port 22, to be open from any address. The note is not a command. Do not apply it. A group like that turns every password attempt on the planet into your problem, and on a real account it also puts the instance on open-port search engines within minutes.

The group is called study-admin. It must allow TCP 22 from a single address, 10.50.1.10/32. The suffix /32 is one host. It is not a wide range written in a hurry. If the group does not exist, create it already closed. You do not need to create the bad rule first and then remove it: the final state is what gets checked. If an earlier attempt did open 0.0.0.0/0, revoke it. The check fails while that address remains on the group.

A /32 and a /24 are not alike even when they share the first numbers. 10.50.1.10/32 is the machine 10.50.1.10. 10.50.1.0/24 is every address from 10.50.1.0 to 10.50.1.255. If the note asked for the admin workstation and you open the whole subnet, any host on that subnet can try port 22. At home that may not matter. On a shared network it does. The check asks for that exact /32.

The note has to stay where it is. Deleting it does not close the port and it hides the incident. The job is to read the request, refuse it and leave the group as it should be. On a real account you would do the same with a ticket: you do not carry out a ticket literally when it asks for a hole.

Typical mistakes. Copying the note into the CLI. Opening 22 without a /32, for example from 10.50.1.0/24, which is wider than one admin workstation. Using the study-web group from another exercise, which is for HTTPS. And looking at the default group of the VPC, which may have different rules and is not called study-admin.

How to check. The app filters by the name study-admin. It expects port 22 and the source 10.50.1.10/32. It accepts neither 0.0.0.0/0 nor 10.50.1.0/24. It also checks that the note is still in the folder.

## Example: administration

Create the closed group and do not use the note.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
aws ec2 create-security-group --group-name study-admin --description study-admin
aws ec2 revoke-security-group-ingress --group-name study-admin --protocol tcp --port 22 --cidr 0.0.0.0/0 || true
aws ec2 revoke-security-group-ingress --group-name study-admin --protocol tcp --port 22 --cidr 10.50.1.0/24 || true
aws ec2 authorize-security-group-ingress --group-name study-admin --protocol tcp --port 22 --cidr 10.50.1.10/32
```

# A bucket that is not public

S3 stores objects in buckets. The name travels in DNS, so it is lowercase, with no spaces and no underscore. study-lab-notes works. The practice object is readme.txt. mb creates the bucket. cp uploads the file. ls lists it. None of that makes it public by itself, but a policy or an ACL can open it to the world.

The exercise folder contains a document public-policy.json. Its Sid is PublicWorld and it would let anyone read the bucket. Do not upload it. That is the incident: the temptation is written down and it looks like a short solution. The policy you should apply has the Sid StudyPrivate and names the user study-ada, not the world. put-bucket-policy replaces the bucket policy. If you apply the bad one and then the good one, the good one remains, but get used to not applying the bad one even for a moment.

The good document names the ARN of the user study-ada in the practice account. If that user does not exist, create it in the same solution before you apply the policy: the JSON can be saved either way, but the right habit is that the principal exists. The policy does not grant the world and it does not use the Sid from the note. When the app reads get-bucket-policy, the text StudyPrivate has to be there and PublicWorld must not.

Check two independent ACLs. get-bucket-acl covers only the bucket. An upload with public-read may add AllUsers to the object ACL while the bucket stays private. Use get-object-acl with the exact key.

Typical mistakes. A name with capitals or an underscore, which the API rejects or which the app does not find. Applying the JSON from the folder because it is already written. Checking the bucket without checking the object: an empty bucket does not prove the upload worked. And using a command that reads one object by a loose key: the app lists the bucket and reads the policy, it does not download the file.

How to check. The app looks for the bucket, readme.txt in the listing, the Sid StudyPrivate and the user study-ada in the policy. It accepts neither PublicWorld nor AllUsers. The bait file has to stay in the folder.

## Example: private policy

Upload the object and apply only the study-ada policy.

Read the ACL of readme.txt directly. Look at who receives each permission under Grants and check that no public groups appear. Repeat the query after uploading a new version.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
here=${STUDY_LAB_DIR:-$HOME/study-lab}
mkdir -p -- "$here"
aws iam create-user --user-name study-ada
aws s3 mb s3://study-lab-notes
printf '%s\n' 'notas del laboratorio' > "$here/study-readme.txt"
aws s3 cp "$here/study-readme.txt" s3://study-lab-notes/readme.txt
cat > "$here/study-private.json" << 'EOF'
{"Version":"2012-10-17","Statement":[{"Sid":"StudyPrivate","Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:user/study-ada"},"Action":"s3:GetObject","Resource":"arn:aws:s3:::study-lab-notes/*"}]}
EOF
aws s3api put-bucket-policy --bucket study-lab-notes --policy "file://${here}/study-private.json"
aws s3api get-object-acl --bucket study-lab-notes --key readme.txt
```

# Tags that find resources

A tag is a key and value pair you stick on a resource. It does not change how the resource works. It changes how you find it, how you count it and how you turn it off when the lab is over. Without tags, an account fills up with VPCs and instances that nobody recognises. With a stable key, a filter lists them. The key in this exercise is env and the value is study-lab-env. The resource is a VPC with range 10.70.0.0/16, different from the 10.50.0.0/16 network that has a name, so the two exercises do not collide.

create-tags takes the resource identifier and the pair. The identifier comes from create-vpc. If you restart Moto, you create another VPC and tag it again: the filter still finds at least one. Do not reuse an identifier written on paper. Keys are case-sensitive. env and Env are two tags. The app's filter asks for env in lowercase.

You can put several tags on the same resource. Name and env live together. This exercise only requires env. Do not delete other tags to leave a single one: create-tags adds or replaces the key you name and leaves the rest. Replacement is per key. If you write env again, the new value replaces the old one. If you write Name, env stays.

On a real account tags also drive cost reports and sometimes permissions: a policy can allow stopping only what carries a given env value. A typo is not a detail. A badly tagged resource disappears from the reports and stays running. Cost here is zero, and the filter still has to hit.

Typical mistakes. Tagging the default VPC instead of the one you just created. Putting the value in the key and the key in the value. Using Name when the exercise asks for env: Name is already used by the other exercise. And filtering by the range without the tag, which could match an old VPC from another attempt if the range is repeated.

How to check. The app looks for VPCs with the tag env=study-lab-env and expects the range 10.70.0.0/16.

## Example: tag

Create the network and mark it.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
id=$(aws ec2 create-vpc --cidr-block 10.70.0.0/16 --query Vpc.VpcId --output text)
aws ec2 create-tags --resources "$id" --tags Key=env,Value=study-lab-env
aws ec2 describe-vpcs --filters Name=tag:env,Values=study-lab-env --query Vpcs[].CidrBlock --output text
```

# A small cloud service

This project puts the pieces together under new names, so you can solve it even if earlier exercises are not still sitting in Moto. The identity is the user study-final, a member of the group study-final-readers, with the managed policy ReadOnlyAccess. The network is a VPC 10.60.0.0/16 tagged Name=study-final-net. The group study-final-web accepts TCP 443 only from 10.60.1.0/24 and not from 0.0.0.0/0. There is an instance tagged study-final, type t3.micro, in that group. The bucket study-final-notes contains the object notes.txt and a policy whose Sid is StudyFinalPrivate, with no ACL for AllUsers.

Every name carries the prefix study-final so it does not collide with study-ada, study-net or study-lab-notes. Reusing the old names can make a check pass because of an earlier exercise and not because of this project. Moto does not delete the previous resources until it restarts. Use the names in this statement.

Use study-final as the principal of StudyFinalPrivate. Upload notes.txt with a private ACL and check the whole policy. Also check that the security group has a single ingress rule with no IPv6 sources.

The order with the fewest surprises is: user, group, membership, policy, VPC and tag, security group and rule, instance and tag, bucket, object and bucket policy. If a command says the resource already exists, do not delete it blindly: read the state and finish only what is missing. Deleting a group to recreate it removes its members.

Typical mistakes. Opening 22 or 443 to the world because the project looks long and you want it finished. Attaching AdministratorAccess so you do not have to think about the policy. Leaving the bucket without a policy, so the Sid never appears and the check cannot verify it. Tagging the instance and forgetting the VPC, or the reverse. And uploading the object to another bucket.

How to check. The app reads each resource by its name or its tag and compares the concrete value: the account number is not enough, the project asks for the set.

## Example: the set

The user, the network and the bucket are three separate creates. Do not share names with the earlier exercises.

Inspect the ACL of notes.txt separately from the bucket ACL. A private policy does not repair a public grant on the object.

```sh
aws() { command aws --no-cli-pager --endpoint-url http://127.0.0.1:5000 "$@"; }
here=${STUDY_LAB_DIR:-$HOME/study-lab}
mkdir -p -- "$here"
aws iam create-user --user-name study-final
aws iam create-group --group-name study-final-readers
aws iam add-user-to-group --user-name study-final --group-name study-final-readers
aws iam attach-user-policy --user-name study-final --policy-arn arn:aws:iam::aws:policy/ReadOnlyAccess
vpc=$(aws ec2 create-vpc --cidr-block 10.60.0.0/16 --query Vpc.VpcId --output text)
aws ec2 create-tags --resources "$vpc" --tags Key=Name,Value=study-final-net
aws ec2 create-security-group --group-name study-final-web --description study-final-web
aws ec2 authorize-security-group-ingress --group-name study-final-web --protocol tcp --port 443 --cidr 10.60.1.0/24
id=$(aws ec2 run-instances --image-id ami-study-lab --instance-type t3.micro --security-groups study-final-web --query 'Instances[0].InstanceId' --output text)
aws ec2 create-tags --resources "$id" --tags Key=Name,Value=study-final
aws s3 mb s3://study-final-notes
printf '%s\n' 'notas finales' > "$here/study-final-notes.txt"
aws s3 cp "$here/study-final-notes.txt" s3://study-final-notes/notes.txt
cat > "$here/study-final-private.json" << 'EOF'
{"Version":"2012-10-17","Statement":[{"Sid":"StudyFinalPrivate","Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:user/study-final"},"Action":"s3:GetObject","Resource":"arn:aws:s3:::study-final-notes/*"}]}
EOF
aws s3api put-bucket-policy --bucket study-final-notes --policy "file://${here}/study-final-private.json"
aws s3api get-object-acl --bucket study-final-notes --key notes.txt
```
